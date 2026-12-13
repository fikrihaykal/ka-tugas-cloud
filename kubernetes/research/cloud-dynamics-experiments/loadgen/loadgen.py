#!/usr/bin/env python3
"""Dependency-free controlled HTTP workload generator for Cloud Dynamics controlled experiments.

Workloads:
  homepage  one GET of --url per unit of load (rate = requests per second)
  full      one Online Boutique shopping session per unit of load (rate = sessions per second):
            home, optional currency change, 2-3 product pages, optional add-to-cart, optional checkout.
            Each session keeps its own cookie. workload.csv keeps its columns: "sent" counts sessions
            started, success/failed/latency count individual requests; per-step numbers go to
            --endpoint-output.
"""
import argparse, csv, math, random, statistics, threading, time
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
from urllib.parse import urlencode
from urllib.request import Request, urlopen, build_opener, HTTPCookieProcessor
from urllib.error import URLError, HTTPError

UA = {"User-Agent": "cloud-dynamics-stage3/1.0"}
PRODUCTS = ["0PUK6V6EV0", "1YMWWN1N4O", "2ZYFJ3GM2N", "66VCHSJNUP", "6E92ZMYYFZ",
            "9SIQT8TOJO", "L9ECAV7KIM", "LS4PSXUNUM", "OLJCESPC7Z"]
CURRENCIES = ["EUR", "USD", "JPY", "GBP", "CAD"]
# Default values of the Online Boutique checkout form (test card accepted by paymentservice).
CHECKOUT_FORM = {"email": "someone@example.com", "street_address": "1600 Amphitheatre Parkway",
                 "zip_code": "94043", "city": "Mountain View", "state": "CA", "country": "United States",
                 "credit_card_number": "4432801561520454", "credit_card_cvv": "672",
                 "credit_card_expiration_month": "1", "credit_card_expiration_year": "2027"}
P_CURRENCY, P_ADD_TO_CART, P_CHECKOUT = 0.20, 0.60, 0.25

def args():
    p = argparse.ArgumentParser()
    p.add_argument("--url", required=True)
    p.add_argument("--profile", choices=["constant","ramp","burst","burst-flash-sale","periodic","variable","step"], required=True)
    p.add_argument("--duration", type=float, required=True)
    p.add_argument("--timeout", type=float, default=5)
    p.add_argument("--sample-interval", type=float, default=1)
    p.add_argument("--output")
    p.add_argument("--discard-output", action="store_true")
    p.add_argument("--rps", type=float)
    p.add_argument("--start-rps", type=float)
    p.add_argument("--end-rps", type=float)
    p.add_argument("--base-rps", type=float)
    p.add_argument("--burst-rps", type=float)
    p.add_argument("--burst-start", type=float, default=0)
    p.add_argument("--burst-duration", type=float, default=0)
    p.add_argument("--decay-duration", type=float, default=0)
    p.add_argument("--min-rps", type=float)
    p.add_argument("--max-rps", type=float)
    p.add_argument("--period-seconds", type=float, default=60)
    p.add_argument("--change-interval", type=float, default=30)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--workers", type=int, default=256)
    p.add_argument("--steps", help="step profile: rps:seconds,rps:seconds,...")
    p.add_argument("--workload", choices=["homepage", "full"], default="homepage")
    p.add_argument("--endpoint-output", help="per-step CSV (full workload)")
    return p.parse_args()

def percentile(vals, q):
    if not vals: return 0.0
    s = sorted(vals)
    i = min(len(s)-1, max(0, math.ceil(q*len(s))-1))
    return s[i]

def target_rate(a, elapsed, rng, variable_state):
    if a.profile == "step":
        t = 0.0
        for rps, secs in a._steps:
            t += secs
            if elapsed < t:
                return rps
        return a._steps[-1][0]
    if a.profile == "constant":
        return max(0.0, a.rps)
    if a.profile == "ramp":
        f = min(1.0, max(0.0, elapsed / max(a.duration, 1e-9)))
        return max(0.0, a.start_rps + (a.end_rps-a.start_rps)*f)
    if a.profile == "burst":
        inside = a.burst_start <= elapsed < a.burst_start + a.burst_duration
        return max(0.0, a.burst_rps if inside else a.base_rps)
    if a.profile == "burst-flash-sale":
        peak_end = a.burst_start + a.burst_duration
        decay_end = peak_end + a.decay_duration
        if elapsed < a.burst_start:
            return max(0.0, a.base_rps)
        if elapsed < peak_end:
            return max(0.0, a.burst_rps)
        if elapsed < decay_end and a.decay_duration > 0:
            frac = (elapsed - peak_end) / a.decay_duration
            return max(0.0, a.burst_rps + (a.base_rps - a.burst_rps) * frac)
        return max(0.0, a.base_rps)
    if a.profile == "periodic":
        mid = (a.min_rps+a.max_rps)/2
        amp = (a.max_rps-a.min_rps)/2
        return max(0.0, mid + amp*math.sin(2*math.pi*elapsed/max(a.period_seconds,1e-9)))
    bucket = int(elapsed // max(a.change_interval, 1e-9))
    if variable_state[0] != bucket:
        variable_state[:] = [bucket, rng.uniform(a.min_rps, a.max_rps)]
    return max(0.0, variable_state[1])

class Results:
    """Completed requests, drained once per sample interval."""
    def __init__(self):
        self.lock = threading.Lock()
        self.items = []
    def add(self, endpoint, ok, ms):
        with self.lock:
            self.items.append((endpoint, ok, ms))
    def drain(self):
        with self.lock:
            items, self.items = self.items, []
        return items

def timed(open_fn, req, timeout):
    t0 = time.perf_counter()
    ok = False
    try:
        with open_fn(req, timeout=timeout) as r:
            r.read(1)
            ok = 200 <= getattr(r, "status", 200) < 400
    except (URLError, HTTPError, TimeoutError, OSError):
        ok = False
    return ok, (time.perf_counter()-t0)*1000.0

def one_request(url, timeout, results):
    ok, ms = timed(urlopen, Request(url, headers=UA), timeout)
    results.add("home", ok, ms)

def one_session(base, timeout, results, seed):
    """One shopper. Stops at the first failed step, like a user who gives up."""
    rng = random.Random(seed)
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    def step(name, path, form=None):
        data = urlencode(form).encode() if form else None
        ok, ms = timed(opener.open, Request(base + path, data=data, headers=UA), timeout)
        results.add(name, ok, ms)
        return ok
    if not step("home", "/"):
        return
    if rng.random() < P_CURRENCY and not step("set_currency", "/setCurrency", {"currency_code": rng.choice(CURRENCIES)}):
        return
    viewed = rng.sample(PRODUCTS, rng.randint(2, 3))
    for pid in viewed:
        if not step("product", f"/product/{pid}"):
            return
    if rng.random() >= P_ADD_TO_CART:
        return
    # POST /cart answers 302 to /cart, so this step also renders the cart page.
    if not step("add_to_cart", "/cart", {"product_id": viewed[-1], "quantity": rng.choice([1, 2, 3])}):
        return
    if rng.random() < P_CHECKOUT:
        step("checkout", "/cart/checkout", CHECKOUT_FORM)

def main():
    a = args()
    if a.profile == "step":
        a._steps = [(float(x.split(":")[0]), float(x.split(":")[1])) for x in a.steps.split(",")]
    rng = random.Random(a.seed)
    variable_state = [-1, 0.0]
    start = time.monotonic()
    next_sample = start + a.sample_interval
    next_send = start
    results = Results()
    interval_sent = 0
    base = a.url.rstrip("/")

    out = writer = eout = ewriter = None
    if not a.discard_output:
        if not a.output:
            raise SystemExit("--output is required unless --discard-output is used")
        out = open(a.output, "w", newline="")
        writer = csv.writer(out)
        writer.writerow(["timestamp_epoch","elapsed_s","target_rps","sent","success","failed",
                         "achieved_rps","mean_latency_ms","p95_latency_ms"])
        if a.endpoint_output:
            eout = open(a.endpoint_output, "w", newline="")
            ewriter = csv.writer(eout)
            ewriter.writerow(["timestamp_epoch","elapsed_s","endpoint","completed","failed",
                              "mean_latency_ms","p95_latency_ms"])

    def write_sample(items, elapsed, rate):
        success = sum(1 for _, ok, _ in items if ok)
        lat = [ms for _, _, ms in items]
        ts = f"{time.time():.6f}"
        if writer:
            writer.writerow([ts, f"{elapsed:.3f}", f"{rate:.3f}", interval_sent, success, len(items)-success,
                             f"{interval_sent/a.sample_interval:.3f}",
                             f"{statistics.mean(lat) if lat else 0:.3f}", f"{percentile(lat,0.95):.3f}"])
            out.flush()
        if ewriter:
            for ep in sorted({e for e, _, _ in items}):
                sub = [(ok, ms) for e, ok, ms in items if e == ep]
                ms_ = [ms for _, ms in sub]
                ewriter.writerow([ts, f"{elapsed:.3f}", ep, len(sub), sum(1 for ok, _ in sub if not ok),
                                  f"{statistics.mean(ms_):.3f}", f"{percentile(ms_,0.95):.3f}"])
            eout.flush()

    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        while True:
            now = time.monotonic()
            elapsed = now-start
            if elapsed >= a.duration:
                break
            rate = target_rate(a, elapsed, rng, variable_state)
            if rate <= 0:
                time.sleep(min(0.05, a.duration-elapsed))
            elif now >= next_send:
                if a.workload == "full":
                    pool.submit(one_session, base, a.timeout, results, rng.randrange(1 << 30))
                else:
                    pool.submit(one_request, a.url, a.timeout, results)
                interval_sent += 1
                next_send = max(next_send + 1.0/rate, now)
            else:
                time.sleep(min(0.005, next_send-now))

            now = time.monotonic()
            if now >= next_sample:
                sample_elapsed = now-start
                write_sample(results.drain(), sample_elapsed, target_rate(a, sample_elapsed, rng, variable_state))
                interval_sent = 0
                next_sample += a.sample_interval
        # Leaving the with-block waits for outstanding work, without extending offered-load scheduling.
    items = results.drain()
    if items or interval_sent:
        elapsed = time.monotonic()-start
        write_sample(items, elapsed, target_rate(a, min(elapsed, a.duration), rng, variable_state))
    for f in (out, eout):
        if f:
            f.close()

if __name__ == "__main__":
    main()
