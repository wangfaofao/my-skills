---
name: kvm-windows11-vm
description: Build and operate a Windows 11 virtual machine on Linux with KVM/QEMU (OVMF UEFI, vTPM, RDP port-forward, T3 agent channel). Use when the user asks to create/install/set up a Windows 11 (or 10/11 LTSC) VM or virtualize Windows, AND when the user asks to install software / run commands inside an existing Windows VM. Work inside a VM must be handed to the VM's own T3 agent over the T3 environment channel — never RDP, VNC or the QEMU console, those are the human user's channels.
---

# 用 KVM/QEMU 制作并使用 Windows 11 虚拟机

先判断用户要哪一件事，走不同的段：

| 用户说 | 走哪段 |
|---|---|
| "装 / 建 / 做一台 Windows 虚拟机"、给了 ISO | **A. 制作**（本文后半部分） |
| "在虚拟机里装 X"、"在 win11 里跑 Y"、"客机里…"、"VM 里…" | **B. 使用已有虚拟机**（下一节 + `references/operating.md`） |

**铁律：B 段里的一切执行都通过 T3 环境通道完成**（宿主 T3 → 客机 T3 的智能体去执行）。
RDP / VNC / QEMU 控制台是**给人类用户**的通道，agent 一律不许占用——占用会把用户正在用的会话顶掉。

## B. 使用已有虚拟机（客机里装东西 / 执行命令）

> 详细版见 `references/operating.md`（含通道建立、验证、故障排查）。

### B0. 先找虚拟机；找不到就停手

```bash
ls -d ~/vms/*/ 2>/dev/null
ls ~/vms/*/start.sh ~/vms/*/*.qcow2 2>/dev/null
```

一台 VM = 一个目录，里面有 `start.sh` 和 `*.qcow2`。

**如果一台都没有 → 明确回复用户「没有找到虚拟机」，然后结束本次操作。**
不要猜路径、不要顺手新建一台、不要去下载 ISO——用户的需求是在已有机器上做事。

### B1. 唯一的执行通道：T3 环境通道

宿主 T3 把客机 T3 当成一个 **environment** 连起来，宿主就能把任务派给客机里的智能体去执行。

通道参数放在每台 VM 目录的 `t3-env.json`（见 `templates/t3-env.json.tmpl`）：

```json
{ "environmentId": "87db39e2-...", "label": "WIN11-PRO", "guestT3Port": 3773, "hostPort": 13443 }
```

也可以用 `t3_environment_links` 列出已连接环境，按 `label` 找 `environmentId`。

派活用 `delegate_task`：

```
target = {
  environmentId: <客机的 environmentId>,
  providerInstanceId: <目标环境提供的驱动，如 codex>,
  model: <目标环境实际提供的模型 id，如 MiniMax-M3.1-Flash>,
  projectId: <客机上的工程 id>          # 只跑命令时用客机默认工程
}
```

> 模型名要用**目标环境**实际提供的（先跑 `orchestrator_capabilities`），别直接抄宿主自己的 `ccs-minimax-3/...`，会报"模型不可用"。

task 正文模板（把用户原话完整转述进去）：

```
【Windows 11 客机】请在虚拟机里完成：<用户原始指令>
要求：
1. 先摸清环境（系统版本、是否有 winget / choco / PowerShell），再动手
2. 只做用户要求的事；要改系统配置或装驱动，先说明
3. 装完 / 跑完给出真实输出（版本号、路径、报错原文），不要只说"已完成"
4. 需要管理员权限时用 PowerShell 的 Start-Process -Verb RunAs 或计划任务，不要依赖图形界面点确认
5. 完成后回报：做了什么、结果、遗留问题
```

### B2. 通道不通时的自举（不要绕道图形界面）

判定：

```bash
curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:<hostPort>/
```

返回 `000` = 客机的 T3 没有在 `0.0.0.0:<guestT3Port>` 上监听（T3 跨环境调用会先探这个地址，不通就直接失败、不重试）。

修法，按优先级：

1. **让用户做一次最小动作**（约 1 分钟；agent 不要自己去敲图形界面，那会顶掉用户的会话）
   - 客机 T3 设置里打开「局域网访问 / Local network access」，然后重启 T3；**或**
   - 客机管理员 PowerShell 一行：
     ```powershell
     netsh interface portproxy add v4tov4 listenport=3773 listenaddress=0.0.0.0 connectport=3773 connectaddress=127.0.0.1
     ```
   前提：宿主 QEMU 启动参数里有 `hostfwd=tcp:127.0.0.1:<hostPort>-:<guestT3Port>`。
2. **长期方案**：客机里装 `qemu-guest-agent`，宿主用 QMP `guest-exec` 直接在客机执行命令——hypervisor 级通道，连 T3 都不依赖，更不碰图形会话。

### B3. 绝对禁止

- ❌ 用 xfreerdp / FreeRDP 自动化连进客机去执行操作
- ❌ 用 VNC / QEMU 控制台敲键盘、点鼠标
- ❌ 用 QEMU monitor `sendkey` 模拟输入
- ❌ 宿主直接改客机磁盘镜像（除非关机离线改，且先问用户）
- ✅ 图形界面只服务人类；agent 只走 **T3 环境通道**（或 QMP `guest-exec`）

理由与症状见坑位 **#29–#34**。

### B4. 宿主机侧的日常操作（不碰客机）

| 动作 | 命令 |
|---|---|
| 启动 | `~/vms/<vm>/start.sh` |
| 停止 | `~/vms/<vm>/stop.sh`（彻底停；没有看门狗、没有保活） |
| 状态 | `~/vms/<vm>/status.sh` |
| 截图 | `~/vms/<vm>/shot.sh`（QEMU monitor 截图，不影响会话） |
| 人类入口 | RDP `127.0.0.1:13390`、VNC `127.0.0.1:5902`（端口从 `start.sh` 里读） |

通道不通且用户暂时不方便做那一步时：**如实告诉用户需要他做哪一步**，不要偷偷改成 RDP/VNC 自动化。

---

## A. 制作一台 Windows 11 虚拟机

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
- **续行（`\`）之间不要夹注释行**，会吞掉后面所有 QEMU 参数（见坑 #38）；改完用假 qemu dry-run 验证一遍参数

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
见 `references/pitfalls.md`（**38 条**，含症状 / 原因 / 修法）。
- **建机前**通读一遍；
- **在客机里动手前**至少读 #29–#34（通道与人类通道的边界）。

## 操作已有虚拟机
见 `references/operating.md`：怎么找 VM、怎么建通道、怎么派活、通道坏了怎么自举。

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
| `templates/t3-env.json.tmpl` | 通道登记：把客机的 environmentId / 端口写进 VM 目录，agent 才能派活 |
| `references/operating.md` | **使用已有虚拟机**的完整方法（找机 → 建通道 → 派活 → 自举） |
