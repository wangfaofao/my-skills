#!/bin/bash
DIR="$(cd "$(dirname "$0")" && pwd)"
echo "== 进程 =="
pgrep -af "qemu-system-x86_64.*win11" | head -2 || echo "QEMU 未运行"
pgrep -af "swtpm socket" | head -1 || echo "swtpm 未运行"
echo "== 磁盘 =="
qemu-img info -U "$DIR/win11.qcow2" 2>/dev/null | grep -E 'file size|virtual size|disk size' || echo "无磁盘"
echo "== ISO =="
ls -lh "$DIR"/iso/*.iso 2>/dev/null | awk '{print $5, $9}'
echo "== 端口 =="
ss -ltnp 2>/dev/null | grep -E "590${VNC:-1}|${RDP_PORT:-3389}" || echo "无监听"
