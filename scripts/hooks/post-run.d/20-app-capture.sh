#!/usr/bin/env bash
# Stop the capture started in pre-run.d and keep it.
set -euo pipefail
PCAP="$(dirname "$APP")/app.pcap"
[ -f "$PCAP" ] || exit 0
sudo iptables -nvxL OUTPUT | grep NFLOG || true      # packet count, for the job log
sudo pkill -INT -f '[t]cpdump -i nflog:64' || true
sleep 1
cat "$PCAP.log"
sudo cp --no-preserve=all "$PCAP" "$EVIDENCE/app.pcap"
