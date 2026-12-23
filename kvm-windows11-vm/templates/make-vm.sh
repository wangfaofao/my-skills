#!/bin/bash
# 一键建 Windows 11 虚拟机
#   ./make-vm.sh --iso <镜像.iso> --user <用户名> --pass <明文密码> [--name vm1] [--port 13390] [--vnc 2]
#                [--index 4] [--mem 16384] [--cpus 4] [--disk 120G] [--keep]
# 步骤：建目录 → 生成应答文件 → 做应答软盘 → 拷贝脚本 → 启动装机
set -eu
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
ISO=""; USER=""; PASS=""; NAME="win11"; PORT=13390; VNC=2; INDEX=4
MEM=16384; CPUS=4; DISK=120G; KEEP=0
while [ $# -gt 0 ]; do
  case "$1" in
    --iso) ISO="$2"; shift 2;;
    --user) USER="$2"; shift 2;;
    --pass) PASS="$2"; shift 2;;
    --name) NAME="$2"; shift 2;;
    --port) PORT="$2"; shift 2;;
    --vnc) VNC="$2"; shift 2;;
    --index) INDEX="$2"; shift 2;;
    --mem) MEM="$2"; shift 2;;
    --cpus) CPUS="$2"; shift 2;;
    --disk) DISK="$2"; shift 2;;
    --keep) KEEP=1; shift;;
    *) echo "未知参数: $1"; exit 1;;
  esac
done
[ -n "$ISO" ]  || { echo "× 缺少 --iso"; exit 1; }
[ -n "$USER" ] || { echo "× 缺少 --user"; exit 1; }
[ -n "$PASS" ] || { echo "× 缺少 --pass"; exit 1; }
[ -f "$ISO" ]  || { echo "× 找不到镜像: $ISO"; exit 1; }
[ -f /dev/kvm ] || { echo "× 没有 /dev/kvm"; exit 1; }

VMDIR="${VMDIR:-$HOME/vms/$NAME}"
mkdir -p "$VMDIR"/{iso,tpm,shots}
[ -f "$VMDIR/iso/virtio-win.iso" ] || { echo "× 缺少 $VMDIR/iso/virtio-win.iso（virtio 驱动）"; exit 1; }
ln -sf "$ISO" "$VMDIR/iso/win11.iso"
cp /usr/share/OVMF/OVMF_VARS_4M.ms.fd "$VMDIR/OVMF_VARS_4M.fd"

# 应答文件
sed -e "s/__IMAGE_INDEX__/$INDEX/g" \
    -e "s/__USER__/$USER/g" \
    -e "s/__PASS__/$PASS/g" \
    -e "s/__COMPNAME__/$(echo "$NAME" | tr 'a-z' 'A-Z')/g" \
    "$SKILL/templates/unattend.xml.tmpl" > "$VMDIR/autounattend.xml"
python3 -c "import xml.dom.minidom as m;m.parse('$VMDIR/autounattend.xml');print('应答文件 XML OK')"
python3 "$SKILL/templates/mkfloppy.py" "$VMDIR/autounattend.xml" "$VMDIR/answer.img"

# 脚本
for f in start.sh stop.sh status.sh shot.sh watchdog.sh autokey.py mkfloppy.py type.py; do
  [ -f "$SKILL/templates/$f" ] && cp -a "$SKILL/templates/$f" "$VMDIR/" || true
done
sed -e "s|__ISO__|$VMDIR/iso/win11.iso|g" -e "s|__DISK__|$DISK|g" \
    -e "s|__RDP_PORT__|$PORT|g" -e "s|__VNC_PORT__|$VNC|g" \
    -e "s|__VMDIR__|$VMDIR|g" -e "s|MEM:-16384|MEM:-$MEM|" -e "s|CPUS:-4|CPUS:-$CPUS|" \
    "$SKILL/templates/start.sh.tmpl" > "$VMDIR/start.sh"
chmod +x "$VMDIR"/*.sh "$VMDIR"/*.py

echo "→ 启动装机（$VMDIR，RDP 端口 $PORT）"
cd "$VMDIR" && INSTALL=1 ./start.sh
echo
echo "安装进行中（约 15-25 分钟）。监控："
echo "  cd $VMDIR && ./shot.sh          # 截图看进度"
echo "  cd $VMDIR && ./status.sh        # 看状态"
echo "验收（装完后）："
echo "  $SKILL/templates/verify-rdp.sh $PORT $USER '<密码>'"
