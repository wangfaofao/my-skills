---
name: kvm-windows11-vm
description: Build a bootable, unattended Windows 11 virtual machine on Linux with KVM/QEMU (OVMF UEFI, vTPM, RDP over host port-forward). Use when the user asks to install/create/set up a Windows 11 (or 10/11 LTSC) VM, virtualize Windows, make a Windows sandbox/测试机, or wants a Windows VM reachable by RDP. The user supplies the Windows ISO; this skill covers the rest end-to-end (unattended install, drivers, RDP, verification).
---

# 用 KVM/QEMU 制作 Windows 11 虚拟机

一套**全自动**的流程：用户只提供 ISO，其余（分区、语言、账号、RDP、驱动）全部由无人应答文件完成，最后用真实的 RDP 认证来验收。

## 先问清楚（不要替用户猜）

制作前**必须**向用户确认这几项（一次性问完）：

| 项 | 说明 | 建议默认值 |
|---|---|---|
| **Windows ISO 路径** | 用户自己准备的镜像，**本 skill 不负责下载** | 必填 |
| **用户名** | 装出来的本地管理员账号名 | 问用户 |
| **密码** | 明文写进应答文件 | 问用户 |
| 虚拟机目录 / 名称 | 每台 VM 一个独立目录 | `~/vms/<名字>` |
| 内存 / vCPU / 磁盘 | | 16G / 4 / 120G |
| 宿主机 RDP 转发端口 | 宿主机 3389 常被 gnome-remote-desktop 占用 | 13390+ |
| VNC 端口 | 控制台用 | 5900+ |
| 版本（Home/Pro/教育版） | **Home 版不能作为 RDP 服务端** | Pro |

> 密码里若含 `&`、`<`、`>`、引号，写进 XML 时必须转义（`&amp;` `&lt;` `&gt;` `&quot;`）。

## 流程

### 0. 环境自检
```bash
ls -l /dev/kvm                       # KVM 可用
ls /usr/share/OVMF/                  # OVMF 固件
command -v swtpm qemu-system-x86_64  # vTPM + QEMU
df -h /                              # 磁盘空间
```
缺 OVMF/swtpm 时：`sudo apt install ovmf swtpm`（需要用户给 sudo 口令）。

### 1. 读 ISO 的版本清单（选对版本）
Windows 消费者版 ISO 里有多个版本，**必须先看清**再写 `/IMAGE/INDEX`：
```bash
docker run --rm -v /tmp/wim2:/wim ubuntu:24.04 bash -c \
 "apt-get update -qq && apt-get install -y -qq wimtools >/dev/null && wimlib-imagex info /wim/install.wim | grep -E '^Index:|^Display Name:|^Edition ID:'"
```
（install.wim 用 `7z e <iso> sources/install.wim -o/tmp/wim2` 抽出；25H2 的 WIM 里 XML 是压缩的，7z 读不出名字，必须用 wimlib。）

**注意：Windows 11 家庭版不含远程桌面服务端（只有客户端），装完无法用 RDP 登录 → 选专业版。**

### 2. 写无人应答文件 `autounattend.xml`
模板见 `templates/unattend.xml.tmpl`。必须满足的硬性约束：

- `<Password><Value>` **写明文**（oobeSystem pass 不解析 base64！见坑 #1）
- `<ModifyPartitions>` 里 **MSR 分区不能带 `<Format>`**（见坑 #5）
- RunSynchronous 的 `<Path>` **长度 < 259 字符**（见坑 #3）
- 要在目标系统里执行命令，放 `FirstLogonCommands`，**不要**指望 oobeSystem 的 `Microsoft-Windows-Deployment`（见坑 #4）

### 3. 做应答软盘（Windows Setup 会自动搜索 A: 盘的 autounattend.xml）
```bash
pip install pyfatfs          # 保证 FAT12 + 长文件名条目合规
python3 templates/mkfloppy.py autounattend.xml answer.img
```
把 `answer.img` 挂成软盘 `-drive if=floppy,index=0,format=raw,file=answer.img`。
> 不要试图用 xorriso 改 Windows ISO：它的 UDF 树读不出来，产物是几百 KB 的空壳（见坑 #14）。

### 4. 生成启动脚本
模板见 `templates/start.sh.tmpl`。要点：
- q35 + OVMF(`OVMF_CODE_4M.fd` 或 `.secboot.fd`) + `OVMF_VARS_4M.fd`（用 `.ms.fd` 就是微软密钥 enrolled，可开 Secure Boot）
- **磁盘用 AHCI/SATA，不能用 NVMe**（见坑 #6）
- 网卡 e1000（Windows 自带驱动）、显卡 std VGA
- `-netdev user,...,hostfwd=tcp:127.0.0.1:<端口>-:3389`
- vTPM：`swtpm socket --tpm2 --tpmstate dir=...` + `-chardev socket` + `-tpmdev emulator` + `-device tpm-tis`
- **加 `-no-shutdown`**（见坑 #8）
- 启动前把 `OVMF_VARS_4M.fd` 复制一份干净的（见坑 #9）
- `-boot order=c`（磁盘优先），避免每次重启都去试 CD/PXE（见坑 #26）
- **不要用 `exec` 启动 QEMU**（会吃掉后面的辅助脚本，见坑 #21）
- 辅助应答脚本在 QEMU **之前**启动（见坑 #25）

### 5. 启动 + 处理 "Press any key to boot from CD"
OVMF 引导 UEFI 光驱时会有约 2 秒的按键窗口，超时转入 PXE 导致装不了系统。
`templates/autokey.py` 会盯着串口日志，检测到提示立刻连发回车。挂上 `-serial file:serial.log` 才有日志。

### 6. 监控安装（三次重启）
WinPE 装文件 → 重启进 WinPE 做 specialize → 重启进系统做 OOBE。整段约 15–25 分钟。
用 QEMU monitor 截图看进度：
```bash
python3 - <<'PY'
import socket,time
s=socket.socket(socket.AF_UNIX); s.connect('monitor.sock')
time.sleep(0.3); s.sendall(b'screendump "/tmp/s.png" format=png\n'); time.sleep(1)
PY
```

### 7. 验收（必做，别靠猜）
用真实 RDP 客户端做 **auth-only** 认证，一次判定密码对错：
```bash
docker run --rm --network host ubuntu:24.04 bash -c \
 "apt-get update -qq && apt-get install -y -qq freerdp2-x11 xvfb >/dev/null && \
  xvfb-run -a xfreerdp /v:127.0.0.1:<端口> /u:<用户> /p:'<密码>' +auth-only /cert:ignore 2>&1 | tail -3"
```
`exit status 0` = 密码正确；`STATUS_LOGON_FAILURE` = 密码错。

### 8. 交付
给用户：RDP 地址/账号密码、VNC 控制台、启停脚本位置、磁盘与目录结构，并写进 `README.md`。

## 部署后加固
- **不要默认做保活/自动重启**：用户明确要求「停了就是停了」。`stop.sh` 之后彻底停机，不要用看门狗把它拉回来；客户机自己关机时 QEMU 也一并退出（不加 `-no-shutdown`，避免空壳 QEMU 占着内存）。
- QEMU 的 stderr 落盘到 `qemu-stderr.log`，便于事后排查
- 需要给客户机设「不自动睡眠/休眠」的话，交给用户在虚拟机里自己设，不要用保活脚本代替

## 全部坑位
见 `references/pitfalls.md`（**28 条**，含症状 / 原因 / 修法）。**建机前务必读一遍。**

## 现成的脚本
| 文件 | 用途 |
|---|---|
| `templates/make-vm.sh` | 一键建机：`./make-vm.sh --iso <镜像> --user <用户名> --pass <明文密码> [--name vm1] [--port 13390] [--index 4]` |
| `templates/unattend.xml.tmpl` | 无人应答模板（明文密码 / MSR 不格式化 / 命令 <259 字符） |
| `templates/start.sh.tmpl` | QEMU 启动脚本（q35+OVMF+AHCI+e1000+vTPM+hostfwd+-no-shutdown） |
| `templates/mkfloppy.py` | 生成 FAT12 应答软盘（pyfatfs，保证 LFN 合规） |
| `templates/autokey.py` | 处理 OVMF「Press any key to boot from CD」（2 秒窗口） |
| `templates/answerkeys.py` | 自动按「否」应答 25H2 Setup 的「你确定要退出吗?」 |
| `templates/verify-rdp.sh` | 用真实 RDP 认证验收密码（`exit status 0` = 对） |
| `templates/shot.sh` | 通过 QEMU monitor 截图 |
