#!/bin/bash
DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -S "$DIR/monitor.sock" ]; then
  python3 - "$DIR/monitor.sock" <<'PY'
import socket,sys,time
try:
    s=socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); s.sendall(b"quit\n"); time.sleep(0.5)
except Exception: pass
PY
fi
sleep 2
[ -f "$DIR/qemu.pid" ] && kill "$(cat "$DIR/qemu.pid")" 2>/dev/null
rm -f "$DIR/qemu.pid"
for p in $(pgrep -f "swtpm socket" 2>/dev/null); do
  [ "$p" = "$$" ] || kill "$p" 2>/dev/null
done
echo "已停止"
