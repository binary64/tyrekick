#!/usr/bin/env bash
# Capture only what the app's user sends, so the runner's own traffic (GitHub, Azure) can't
# end up in the results. The kernel copies the packets out by owner. If any of it fails there
# is no app.pcap, and checks/_net.py falls back to the strace log. Read by checks/network.py.
set -euo pipefail
PCAP="$(dirname "$APP")/app.pcap"
sudo tcpdump -i nflog:64 -U -w "$PCAP" >/dev/null 2>"$PCAP.log" &
for _ in $(seq 1 50); do
  grep -q 'listening on' "$PCAP.log" && break
  sleep 0.1
done
grep -q 'listening on' "$PCAP.log" || { cat "$PCAP.log"; exit 1; }
for tables in iptables ip6tables; do
  sudo "$tables" -I OUTPUT -m owner --uid-owner "$SANDBOX_USER" -j NFLOG --nflog-group 64 --nflog-threshold 1 \
    || { sudo pkill -f '[t]cpdump -i nflog:64'; sudo rm -f "$PCAP"; exit 1; }
done
