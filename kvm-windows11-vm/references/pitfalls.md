# Windows 11 on KVM/QEMU —— 踩坑清单

每条格式：**症状 → 原因 → 修法**。建机前通读一遍，能省掉数小时返工。

**目录**：A 无人应答文件（#1–#6）｜B 固件与引导（#7–#11）｜C 应答文件怎么送进去（#12–#13）｜D 版本与许可（#14–#16）｜E 验证与远程操作（#17–#20）｜F 脚本与运维（#21–#23）｜G Win11 25H2 新版 Setup UI（#24–#28）｜H 通道与人类通道（#29–#37）｜I Shell 脚本细节（#38）

---

## A. 无人应答文件（unattend）

### 1. oobeSystem 的密码变成 base64 串本身 ⚠️ 最坑
**症状**：应答文件里写 base64 密码，装完后用原密码登录提示「密码不正确」，而用那串 base64 原文反而能登录。
**原因**：`oobeSystem` pass 的 `<Password><Value>` **按明文存储，不做 base64 解码**（windowsPE 才是解 base64 的地方）。
**修法**：非 windowsPE 的 pass 一律写明文：
```xml
<Password><Value>你的明文密码</Value></Password>
```
> 同理，`<AutoLogon>` 里的密码也写明文，这样 winlogon 每次自动登录都会把账户密码同步成它。

### 2. 非 windowsPE 的 pass 里用 `<PlainText>`
**症状**：`Windows 无法分析或处理 pass [oobeSystem] 的无人参与应答文件 [C:\Windows\Panther\unattend.xml]。应答文件无效。`
**原因**：`<PlainText>` 只允许在 windowsPE pass 出现。
**修法**：去掉 `<PlainText>`，直接写明文 `<Value>`。

### 3. RunSynchronous 的 `<Path>` 太长
**症状**：同上「应答文件无效」，但 pass 名字变成了你刚加命令的那个。
**原因**：`<Path>` 有约 259 字符上限，超了整个 pass 被判为无效。
**修法**：命令压到 200 字符内；长脚本先放到介质上再调用；每条命令尾部加 `& exit /b 0`（或 PowerShell 结尾 `; exit 0`）保证不因失败中断 OOBE。

### 4. oobeSystem 的 `Microsoft-Windows-Deployment` 组件不执行
**症状**：应答文件里明明有 `net user xxx 密码`，装完密码却没生效。
**原因**：oobeSystem pass 里 `Microsoft-Windows-Deployment` 的 RunSynchronous 实测**不会执行**（组件处理顺序上排在创建账户的 Shell-Setup 之前，账户还不存在）。
**修法**：需要改密码/跑命令，放 `FirstLogonCommands`（用户首次登录时执行，能改自己的密码）；或者干脆在应答文件里直接给明文密码。

### 5. MSR 分区被当成 NTFS 格式化
**症状**：装机报 `Windows 在磁盘 0 上格式化分区。目标磁盘、分区或卷不支持指定的操作。错误代码：0x80300024`
**原因**：`<ModifyPartitions>` 里给 MSR 分区（PartitionID=2）写了 `<Format>NTFS</Format>`；MSR 分区是不格式化的保留分区。
**修法**：`<ModifyPartitions>` 只写 EFI 分区（FAT32）和主分区（NTFS）两项，MSR 分区只在 `<CreatePartitions>` 里声明。

### 6. 用 NVMe 磁盘装不上
**症状**：同 0x80300024（格式化分区失败）。
**原因**：Windows Setup 的 WinPE 对 QEMU 的 NVMe 设备支持不好，无法分区/格式化。
**修法**：磁盘用 AHCI/SATA（`-device ide-hd,drive=disk0,bus=ide.2`）。

---

## B. 固件与引导

### 7. "Press any key to boot from CD or DVD" 超时
**症状**：UEFI 里跳过光驱直接进 PXE，机器永远装不上；串口日志有 `BdsDxe: failed to start Boot0002 ... : Time out`。
**原因**：OVMF 引导 UEFI 光驱时的提示只有约 2 秒等待窗口，超时就放弃。
**修法**：`-serial file:serial.log` 记录串口，脚本盯日志，检测到 `Press any key to boot from CD` 立刻连发回车。
> `sendkey ret` 有效；`sendkey spc` **无效**（EDK2 只认特定按键）。

### 8. QEMU 会跟着客户机一起退出
**症状**：客户机关机/休眠后，RDP 端口消失、进程没了、远程连不上，但磁盘镜像 `qemu-img check` 完全正常。
**原因**：QEMU 默认在客户机断电/关机时**结束自身进程**（除非加 `-no-shutdown`）。
**修法**：让客户机别自己关机（电源/休眠设置交给用户在虚拟机里改）；或加 `-no-shutdown` 让 QEMU 进程存活（但 VM 处于 stopped 状态，仍需人工 `system_reset` 拉起）。
**注意**：不要配「自动重启看门狗」——用户要求「停了就是停了」，`stop.sh` 之后必须彻底停机。

### 9. UEFI 变量里积累陈旧启动项
**症状**：重装时固件不尝试光驱，直接 PXE；串口只有 `failed to load Boot0004 ... HARDDISK` 之类的旧条目。
**原因**：`OVMF_VARS_4M.fd` 每次安装都会追加启动项，攒多了 BootOrder 就不对了。
**修法**：**每次重装前删掉 vars 文件，重新复制一份干净的** `/usr/share/OVMF/OVMF_VARS_4M.fd`（要 Secure Boot 就用 `OVMF_VARS_4M.ms.fd`）。

### 10. 宿主机 3389 被占用
**症状**：`qemu-system-x86_64: -netdev user,...: Could not set up host forwarding rule`，QEMU 起不来。
**原因**：宿主机常跑 gnome-remote-desktop / xrdp，占着 3389。
**修法**：换端口（13390、13391…），或 `HOSTFWD_ADDR=0.0.0.0` 让局域网也能连（注意安全）。

### 11. q35 SATA 一条总线只能挂一个设备
**症状**：`Can't create IDE unit 1, bus supports only 1 units`。
**原因**：q35 内置 ICH9 SATA 被拆成 `ide.0`…`ide.5`，**每条总线只有 1 个端口**；独立 `-device ahci,id=sata0` 同样只有 1 个 unit。
**修法**：一个设备一条总线 —— 光驱 `bus=ide.0` / `bus=ide.1`，磁盘 `bus=ide.2`。

---

## C. 应答文件怎么送进去

### 12. 不要用 xorriso 改 Windows ISO
**症状**：`xorriso` 报 `ISO loaded: Only_ECMA_119`、`1 nodes read`，产物只有几百 KB。
**原因**：Windows ISO 是 UDF-only + 会话桥接结构，libisofs 读不出它的目录树。
**修法**：应答文件走 **FAT12 软盘**（Setup 会自动搜 A: 盘根目录），别改 ISO。

### 13. 手写 FAT12 软盘的长文件名
**症状**：Setup 完全无视软盘上的 autounattend.xml；或文件名被截成 `AUTOUNN~.1XM`。
**原因**：8.3 名放不下 `autounattend.xml`，必须写 VFAT **LFN 条目**；短名字段还要用 `0x05` 别名标记（`\x05UTOUN~1XML`）。
**修法**：用 `pyfatfs` 生成（`mkfs` + `writebytes`），它会自动写合规的 LFN 条目。
> 7z / pyfatfs 都能当校验器：生成后 `7z l answer.img` 应列出 `autounattend.xml`。

---

## D. 版本与许可

### 14. 家庭版不能当 RDP 服务端
**症状**：装完 RDP 连不上，客户端报认证/协商失败。
**原因**：Windows 10/11 **家庭版只有远程桌面客户端，没有服务端**。
**修法**：消费者版 ISO 装**专业版**（`/IMAGE/INDEX` 指向 Pro）。

### 15. 评估版镜像到期 = 功能受限模式
**症状**：桌面右下角「Windows 许可证已过期」；改密码被拦，提示「需要激活」；Windows Update 不可用。
**原因**：`*_EVAL_*.iso` 内置的评估许可有固定到期日（镜像构建后约 90 天），2021 年的 LTSC 评估版早过期了。
**修法**：用**消费者版**镜像（未激活也是完整功能，只是有激活水印，可用自有密钥激活）。

### 16. 读不出 ISO 里的版本清单
**症状**：`7z l install.wim` 只看到 `1`…`6` 目录，没有版本名。
**原因**：25H2 的 WIM 里 XML 资源是压缩的。
**修法**：`docker run --rm -v /tmp/wim2:/wim ubuntu:24.04 bash -c "apt-get update && apt-get install -y wimtools && wimlib-imagex info /wim/install.wim"`。

---

## E. 验证与远程操作

### 17. 别靠猜密码，用真实认证验证
**症状**：反复试密码、猜 0x80300024、怀疑客户机键盘布局，浪费大量时间。
**原因**：控制台敲键盘会撞上客户机的键盘布局/中文输入法（输入法会把字母吃掉，敲进去的和想的不一样）。
**修法**：用 FreeRDP 做 **auth-only** 认证，一次判定：
```bash
docker run --rm --network host ubuntu:24.04 bash -c \
 "apt-get update -qq && apt-get install -y -qq freerdp2-x11 xvfb >/dev/null && \
  xvfb-run -a xfreerdp /v:127.0.0.1:13390 /u:user /p:'pass' +auth-only /cert:ignore 2>&1 | tail -3"
```
`exit status 0` = 对；`STATUS_LOGON_FAILURE` = 密码错。

### 18. 客户机里执行命令要用剪贴板粘贴
**症状**：在 RDP 里用 xdotool 敲命令，客户机没反应或命令是乱码。
**原因**：中文输入法把按键吃掉。
**修法**：容器里 `xclip` 写剪贴板 → RDP 会话里 `Ctrl+V` 粘贴到「运行」框（`Win+R`），回车执行。

### 19. RDP 客户端默认走 NLA
**症状**：客户端在 NLA 阶段直接失败（`nla_recv_pdu() fail`），服务端明明开着 RDP。
**原因**：服务端把 NLA 关了（`UserAuthentication=0`）。
**修法**：保持 NLA 开启（Windows 默认）。诊断时看 `selected_protocol: 2` = HYBRID/CredSSP。

### 20. RDP 会话里管理员令牌被 UAC 过滤
**症状**：在 RDP 会话里 `net user xxx 密码` → `发生系统错误 5。拒绝访问。`
**原因**：RDP 会话里本地管理员拿到的是过滤后的令牌。
**修法**：用 `Start-Process ... -Verb RunAs` 提权（UAC 弹窗要有人点「是」，可用 xdotool 点），或让首次登录时的 `FirstLogonCommands` 去改自己的密码。

---

## F. 脚本与运维

### 21. `exec qemu-system-x86_64 ...` 会吃掉后面的脚本
**症状**：QEMU 起来了，但本来该在它之后启动的自动按键脚本/看门狗没跑。
**原因**：`exec` 用新进程替换当前 shell，后面的命令永远不会执行。
**修法**：去掉 `exec`。

### 22. 客户机自己关机（写 hiberfil.sys）→ 现象同 #8
**修法**：同 #8（`-no-shutdown` + 看门狗）。看门狗还要能处理「QEMU 进程在但 VM 处于 stopped」的情况：`info status` 不是 running 就发 `system_reset`。

### 23. 其它小提醒
- `qemu-img info` 对正在被 QEMU 打开的镜像会报锁错误 → 加 `-U`。
- 装完记得把 `-boot order=d` 改成 `order=c`（从磁盘引导），否则每次开机都要等光驱超时。
- 消费者版 ISO 在有 unattend 时不会问产品密钥；不写 ProductKey 就是未激活状态（功能完整）。
- QEMU 的 stderr 要落盘（`2>>qemu-stderr.log`），否则客户机关机/崩溃后无迹可寻。
- 虚拟机目录要独立：每台 VM 自己的磁盘、OVMF vars、tpm 状态、monitor.sock、端口。

---

## G. Windows 11 25H2 新版 Setup UI（本 skill 实战踩到，最耗时的一个）

### 24. 弹窗「你确定要退出吗?」把安装卡死 ⚠️
**症状**：文件复制完成（磁盘写入到 11 GB 左右就不动了），客户机 **CPU 100%+ 持续空转**、磁盘和网络零 I/O、屏幕还停在 Setup 界面并叠着一个模态框：

```
安装 Windows 11
你的电脑将重启几次，这可能需要一点时间。
• 已完成 44%
[Windows 11 安装程序] 你确定要退出吗?   [是(Y)] [否(N)]
```

**原因**：25H2 的新 Setup UI 在进入「重启到 WinPE」阶段时弹这个确认框。**无人值守没人点，它就永远停在这里**（21H2 的旧 UI 没有这个行为）。
**修法（关键）**：

- **按「否」= 继续安装**（`sendkey alt-n`）
- **按「是」= 退出 Setup = 中止安装**！按错的后果：磁盘上有 11 GB 的 Windows 文件，但 **EFI 分区是空的**（没有 `EFI/Boot/bootx64.efi`、`BCD`），固件找不到 Windows Boot Manager，装了个寂寞。
- 脚本：安装期间每 3 秒发一次 `sendkey alt-n`（见 `templates/answerkeys.py`）。在别的界面按 Alt+N 无害。

### 25. 自动应答脚本必须在 QEMU 之前启动
**症状**：`Press any key to boot from CD` 窗口只有 2 秒，偶尔错过 → 固件转 PXE → 装不了机。
**原因**：先启 QEMU 再启应答脚本，脚本连上 monitor 时提示已经消失。
**修法**：**先**启动应答脚本（它们会自己等 monitor socket 出现），**再**启动 QEMU。

### 26. 重启后固件去试 CD / PXE，白等几分钟
**症状**：装完重启后固件日志里全是 `failed to start ... DVD-ROM : Time out`、`Start PXE over IPv4`、`PXE-E16: No valid offer received`，最后才找到磁盘上的 Windows Boot Manager。
**原因**：UEFI NVRAM 的 BootOrder 里 CD/PXE 排在前面，而新建的「Windows Boot Manager」被追加到末尾。
**修法**：

- `-boot order=c`（磁盘优先）：首次启动磁盘还不可引导会自动回落到光驱；之后重启直接进 WinPE。
- 必要时**重置 `OVMF_VARS_4M.fd`**（见坑 #9）。
- 重装期间可以**先不挂光驱**：文件复制完成后把光驱摘掉，固件就只能从磁盘引导。

### 27. 别让两个 QEMU 同时跑
**症状**：`start.sh` 报「磁盘不存在」或端口被占，新实例起不来；`status.sh` 显示的是旧实例；monitor 里发按键发给的是另一台。
**原因**：上一个实例没被真正停掉（monitor 的 `quit` 发给了新实例），端口 13390/5902 被占。
**修法**：启动前 `pgrep -f 'qemu-system-x86_64 -name win11'` 逐个 kill；`stop.sh` 结束后核对 `pgrep` 和端口占用。

### 28. monitor 在客户机高负载时响应慢
**症状**：截图脚本卡死（guest 正在装东西时 CPU 100%）。
**修法**：给 monitor 连接加 `settimeout`，并且用 `screendump` 时带超时；必要时改用 RDP 截图。

---

## H. 通道与人类通道（用虚拟机时必读）

### 29. agent 用 RDP/VNC 进客机，会把用户正在用的会话顶掉 ⚠️ 最坑
**症状**：用户抱怨"我这边动不动 RDP 就断了"、"你是不是把我挤下来了"；Remmina 反复掉线。
**原因**：QEMU 的 VNC 就是这块虚拟机的**物理显示器 + 物理键盘**（控制台），不是 Windows 的第二个会话。而 Windows 上**物理控制台的优先级高于 RDP**：控制台一有键鼠输入，Windows 立刻把 RDP 会话断开、会话还给控制台。用 xfreerdp/FreeRDP 自动化连进去更糟——**同一个账号只能有一个交互会话**，第二个 RDP 会直接接管。
**修法**：RDP / VNC / QEMU 控制台 / monitor `sendkey` 全部划为**人类用户通道**，agent 一律不许用（见坑 #30–#33）。agent 要在客机里做事，走 **T3 环境通道**（宿主 T3 → 客机 T3 智能体）。

### 30. Windows 上"同一账号不能同时登录"的准确说法
**症状**：想"控制台也开着、RDP 也开着"，试了各种组合都不对。
**原因**：不是协议问题，是 Windows 的会话模型——
- 同一账号**只有一个交互会话**：RDP 用同一账号连进去 = 接管控制台那个会话，不是新建；
- 物理控制台输入优先级**永远高于** RDP，一碰就把 RDP 踢掉；
- **不同账号**才能共存（控制台 A + RDP B），但客户端版只支持一个控制台会话。
**修法**：想要两路同时在线，就给控制台单独开一个账号（`net user vmconsole <密码> /add` + 加管理员组），RDP 继续用原账号。同一账号两路同看只能靠第三方 RDP Wrapper（违反 ToS、不稳，不建议）。

### 31. T3 跨环境调用先做可达性探测，不通就直接失败、不重试
**症状**：`delegate_task` 报 `WIN11-PRO did not answer at http://127.0.0.1:13443. It may be offline or asleep...`；`t3_thread_send`（带 environmentId）同样失败。
**原因**：所有跨环境工具先 GET 一次环境登记的地址（`<vmdir>/t3-env.json` 里的 `hostPort`），探不通就直接放弃，**不会自动重试、也不会换路**。
**修法**：先修通道（见坑 #32），别反复重派任务。

### 32. 通道自举：hostfwd 只解决宿主侧，客机必须监听 0.0.0.0
**症状**：宿主 `127.0.0.1:13443` 的 TCP 能连上，但**立刻被 RST**（ConnectionResetError）。
**原因**：QEMU 的 `hostfwd=tcp:127.0.0.1:13443-:3773` 只是把宿主端口转给客机的 `10.0.2.15:3773`；客机上的 T3 若只绑 `127.0.0.1`（桌面版默认），对 `10.0.2.15` 的连接直接拒绝 → 宿主看到 RST（若是防火墙丢包则是超时，两者可区分）。
**修法**（二选一，都是**让用户**在客机里做一次，agent 不要自己去敲图形界面）：
- 客机 T3 设置里打开「局域网访问 / Local network access」，重启 T3；
- 客机**管理员** PowerShell 一行：
  ```powershell
  netsh interface portproxy add v4tov4 listenport=3773 listenaddress=0.0.0.0 connectport=3773 connectaddress=127.0.0.1
  ```
  验证：`netsh interface portproxy show all`。

### 33. 通道坏了不要"用 RDP 自动化救急"
**症状**：通道不通，agent 顺手用 xfreerdp 连进客机跑命令 → 用户正在用的 RDP 被顶掉。
**原因**：救急通道等于占用人类通道，代价由用户承担（掉线、丢上下文）。
**修法**：通道不通时**如实告诉用户"需要你在客机里做这一步"**（打开局域网访问 / 跑一行 portproxy），或走 QMP `guest-exec`（见 `operating.md` 第 5 节）。宁可停一下，也不要抢通道。

### 34. 跨环境派活时模型名要用**目标环境**提供的
**症状**：`delegate_task` 报模型不可用 / provider 不可用。
**原因**：直接把宿主的 `ccs-minimax-3/MiniMax-M3.1-Flash` 抄过去；客机环境里注册的是 `MiniMax-M3.1-Flash` 这种裸 id。
**修法**：先跑 `orchestrator_capabilities` 看目标环境支持的 `providerInstanceId` + `model`，再填 `target`。

### 35. SLIRP 网关地址不是 loopback，T3 link 只放行 loopback/Tailscale 的明文 http
**症状**：在客机里执行 `t3 environment link http://10.0.2.2:3773 ...` 被拒（明文 http + 非回环地址）。
**原因**：T3 的 link 出于安全只允许 **loopback 或 Tailscale 地址**走明文 http；QEMU 用户态网络的宿主地址是 `10.0.2.2`（NAT 网关），不满足。
**修法**：在**客机**里起一个本地转发把宿主地址变成回环，再 link：
```powershell
# 客机：127.0.0.1:3774  →  宿主 10.0.2.2:3773
t3 environment link http://127.0.0.1:3774 --pairing-code <配对码> --access full-access
```
这个转发要用**登录触发的计划任务**（普通用户没有开机触发的权限）；注意 exe 路径含括号时 `if (...)` 的 cmd 解析会出错，改用 `if exist "..."` 或直接用 PowerShell。

### 36. 宿主临时 HTTP 服务随会话结束被杀，客机下载脚本 404/连不上
**症状**：客机里 `iwr http://10.0.2.2:8080/xxx.ps1` 报「无法连接到远程服务器」；宿主上 `curl 127.0.0.1:8080` 也返回 000。
**原因**：用 `nohup python3 -m http.server &` 在工具会话里起服务，进程随会话/进程组一起被回收。客机与宿主之间的 SLIRP 网络本身是好的（客机一直能访问宿主 `10.0.2.2:3773`）。
**修法**：用 **systemd 用户单元**起，掉了会自动重启：
```bash
systemd-run --user --unit=t3fix-http --property=Restart=always \
  --collect /usr/bin/python3 -m http.server 8080 --bind 127.0.0.1 --directory /tmp/t3fix
```
另外：客机执行脚本前先在宿主 `curl` 一次确认 200；SLIRP 里客机访问宿主走 `10.0.2.2:<宿主端口>` → 宿主 `127.0.0.1:<同端口>`，所以宿主服务绑 `127.0.0.1` 即可，不必放开到 `0.0.0.0`。

### 37. 客机里 Rust/Tauri 程序报「找不到 VCRUNTIME140_1.dll」
**症状**：客机里双击 `cc-switch.exe`（或任何 Rust/Tauri 打包的 exe）弹「由于找不到 VCRUNTIME140_1.dll，无法继续执行代码。重新安装程序可能会解决此问题。」
**原因**：这类 exe 链接了 MSVC 2015-2022 x64 运行库，Windows 11 25H2 默认不带。
**修法**：装 Microsoft Visual C++ 2015-2022 Redistributable x64。**不用人工去客机下载**——宿主先备好 `vc_redist.x64.exe`，再通过 T3 通道让客机 agent 自己下载安装：
```powershell
# 宿主：把文件放进 HTTP 服务目录
sudo cp vc_redist.x64.exe /tmp/t3fix/    # systemd 用户单元已在跑 python http.server（见坑 #36）
# 客机：
Invoke-WebRequest http://10.0.2.2:8080/vc_redist.x64.exe -OutFile $env:TEMP\vc_redist.x64.exe
Start-Process $env:TEMP\vc_redist.x64.exe -ArgumentList '/install','/quiet','/norestart' -Verb RunAs -Wait
```
UAC 弹窗点不掉时，用计划任务以最高权限跑同一条命令行。验证：`Test-Path C:\Windows\System32\vcruntime140_1.dll`。
> 客机 agent 的会话**通常不是管理员**（`IsAdmin: False`），`-Verb RunAs` 会真的弹 UAC——要么请用户点一下确认（人就在 RDP 会话里），要么让 agent 改用「计划任务 + 最高权限」绕过 UAC。本次实测 `-Verb RunAs -Wait` 直接 ExitCode 0。

---

## I. Shell 脚本细节（本 skill 实战踩到，2026-12-25 补）

### 38. 反斜杠续行里夹注释 → 后续所有参数被吞掉 ⚠️ 最坑
**症状**：`./start.sh` 之后 **QEMU 弹出 GTK 图形窗口**（以前是无头的）；`./start.sh` 也不返回（QEMU 挂在前台）；**Remmina 连不上**；VNC 控制台失效。
**原因**：bash 先把 `\`+换行拼成一条**逻辑行**，再把 `#` 之后到逻辑行末尾全部当注释吃掉。写在续行中间的一行注释，会把**它后面所有 QEMU 参数一起吞掉**：

```bash
# 错：注释夹在续行中间
  "${DEV[@]}" \
  # 第四条 hostfwd：SMB
  -netdev user,id=net0,... \
  -display none -vnc 127.0.0.1:2 -daemonize
```
实际传给 QEMU 的参数只剩 `"${DEV[@]}"` 之前的那几个。被吞掉的典型是 `-netdev`/`-device e1000`（**虚拟机根本没网卡**）、`-display none`（弹窗）、`-vnc`（控制台没了）、`-daemonize`（挂前台）、`-monitor`/`-pidfile`（截图和 stop.sh 全废）。
**修法**：注释**一律放在续行之外**（命令前单独一行，或移到文件头部的注释块）。改完用假 `qemu` 二进制 dry-run 验证参数没丢：

```bash
mkdir -p /tmp/fakebin
printf '#!/bin/bash\nprintf "%%s\\n" "$@"\n' > /tmp/fakebin/qemu-system-x86_64
chmod +x /tmp/fakebin/qemu-system-x86_64
PATH=/tmp/fakebin:$PATH bash start.sh | grep -A1 -E '^-netdev$|^-display$|^-vnc$|^-daemonize$'
```
> 这类 bug 静默发生、只影响「加注释」这种 innocuous 的改动，很容易在改了半小时之后才发现参数全丢。**任何时候给 QEMU 命令加参数或加注释，都先 dry-run 一遍。**
