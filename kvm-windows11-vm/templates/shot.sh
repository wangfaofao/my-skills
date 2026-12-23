#!/bin/bash
# 抓取虚拟机屏幕截图
DIR="$(cd "$(dirname "$0")" && pwd)"
OUT="${1:-$DIR/shots/shot-$(date +%H%M%S).png}"
mkdir -p "$(dirname "$OUT")"
python3 - "$DIR/monitor.sock" "$OUT" <<'PY'
import socket,sys,time,os
sock,out=sys.argv[1],sys.argv[2]
s=socket.socket(socket.AF_UNIX); s.connect(sock)
time.sleep(0.3); s.sendall(b"screendump \""+out.encode()+b"\" format=png\n")
time.sleep(1.0)
try: s.recv(65536)
except Exception: pass
s.close()
PY
if [ -f "$OUT" ]; then echo "→ $OUT ($(stat -c%s "$OUT") bytes)"; else
  python3 - "$DIR/monitor.sock" "$OUT" <<'PY'
import socket,sys,time
s=socket.socket(socket.AF_UNIX); s.settimeout(5); s.connect(sys.argv[1])
time.sleep(0.3); s.sendall(b"screendump \""+sys.argv[2].encode()+b"\"\n")
time.sleep(1.0)
PY
  [ -f "$OUT" ] && convert "$OUT" "$OUT" 2>/dev/null && echo "→ $OUT (ppm转png)"
fi
