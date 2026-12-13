#!/bin/sh
# Enable the InPlacePodVerticalScaling feature gate (alpha in Kubernetes 1.27-1.32) on the kind cluster mylab99,
# so ECA-Scaler can change a pod's CPU limit without restarting it. Backups are kept in /root on every node.
#
#   sh eca/enable-inplace-resize.sh          # enable
#   sh eca/enable-inplace-resize.sh revert   # restore the backups
set -eu
CP=mylab99-control-plane
NODES="mylab99-control-plane mylab99-worker mylab99-worker2 mylab99-worker3"
MANIFEST=/etc/kubernetes/manifests/kube-apiserver.yaml
KUBELET=/var/lib/kubelet/config.yaml

if [ "${1-}" = revert ]; then
  docker exec $CP cp /root/kube-apiserver.yaml.bak $MANIFEST
  for n in $NODES; do docker exec $n sh -c "cp /root/kubelet-config.yaml.bak $KUBELET && systemctl restart kubelet"; done
  echo "reverted"
  exit 0
fi

docker exec $CP sh -c "test -f /root/kube-apiserver.yaml.bak || cp $MANIFEST /root/kube-apiserver.yaml.bak"
docker exec $CP sh -c "grep -q InPlacePodVerticalScaling $MANIFEST || sed -i 's|^    - kube-apiserver\$|    - kube-apiserver\n    - --feature-gates=InPlacePodVerticalScaling=true|' $MANIFEST"
for n in $NODES; do
  docker exec $n sh -c "test -f /root/kubelet-config.yaml.bak || cp $KUBELET /root/kubelet-config.yaml.bak
    grep -q InPlacePodVerticalScaling $KUBELET || printf 'featureGates:\n  InPlacePodVerticalScaling: true\n' >> $KUBELET
    systemctl restart kubelet"
done
echo "enabled; check with: kubectl -n kube-system get pod -l component=kube-apiserver -o yaml | grep feature-gates"
