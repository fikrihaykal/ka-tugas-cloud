"""Render laporan HTML ke PDF A4 dengan Chromium (Playwright), lalu simpan pratinjau PNG per halaman.

  python analysis/render_pdf.py <file.html> [folder-png]
"""
import asyncio
import sys
from pathlib import Path

import pypdfium2 as pdfium
from playwright.async_api import async_playwright

FOOT = """<div style="font-family:Inter,sans-serif;font-size:7pt;color:#6b7080;width:100%;padding:0 15mm;display:flex;justify-content:space-between">
<span>{title} · Cloud Experimental Environment</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>"""


async def render(src, out):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page()
        await pg.goto(src.as_uri(), wait_until="networkidle")
        await pg.evaluate("document.fonts.ready")
        foot = FOOT.replace("{title}", await pg.title())
        await pg.pdf(path=str(out), format="A4", print_background=True, prefer_css_page_size=True,
                     display_header_footer=True, header_template="<span></span>", footer_template=foot)
        await b.close()


def main():
    src = Path(sys.argv[1]).resolve()
    out = src.with_suffix(".pdf")
    asyncio.run(render(src, out))
    doc = pdfium.PdfDocument(str(out))
    print(f"{out} ({len(doc)} halaman)")
    if len(sys.argv) > 2:
        d = Path(sys.argv[2])
        d.mkdir(parents=True, exist_ok=True)
        for i in range(len(doc)):
            doc[i].render(scale=1.2).to_pil().save(d / f"p{i + 1:02d}.png")


if __name__ == "__main__":
    main()
