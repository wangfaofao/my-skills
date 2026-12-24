# 使用已有虚拟机：在客机里装东西 / 执行命令

本文件是 `kvm-windows11-vm` skill 的**使用段**。建机见 `SKILL.md` 的 A 段；坑位见 `pitfalls.md`（#29–#34 与本文件直接相关）。

---

## 0. 铁律（先读这段）

| 通道 | 归谁 | agent 能不能用 |
|---|---|---|
| RDP（`127.0.0.1:13390`） | **人类用户** | ❌ 绝对不许 |
| VNC / QEMU 控制台（`127.0.0.1:5902`） | **人类用户** | ❌ 绝对不许 |
| QEMU monitor `sendkey` | 等同控制台 | ❌ 绝对不许 |
| **T3 环境通道**（宿主 T3 → 客机 T3 智能体） | **agent** | ✅ 唯一正规路径 |
| **QMP `guest-exec`**（需客机装 qemu-guest-agent） | agent（hypervisor 级） | ✅ 备选/加固 |

为什么：Windows 上**一个账号只有一个交互会话**，而**物理控制台的优先级高于 RDP**。
VNC 就是这块虚拟机的"物理显示器+键盘"，agent 在 VNC 里一动输入，Windows 立刻把用户正在用的 RDP 会话断开（console takeover）。agent 不是用户，抢通道就是把用户踢下线。

**没有虚拟机时**：明确回复「没有找到虚拟机」并结束，不要新建、不要下载 ISO。

---

## 1. 找机器

```bash
for d in ~/vms/*/; do
  [ -f "$d/start.sh" ] && ls "$d"/*.qcow2 2>/dev/null
done
```

- 判定一台 VM：目录里有 `start.sh` **且** 有 `*.qcow2`。
- 一台都没有 → 回复「没有找到虚拟机」，停手。
- 多台 → 用 `t3-env.json` 里的 `label` / 目录名判断用户指的是哪台；实在分不清就问用户。

每个 VM 目录还应有：

| 文件 | 作用 |
|---|---|
| `start.sh` / `stop.sh` / `status.sh` / `shot.sh` | 宿主侧启停与状态 |
| `*.qcow2` | 磁盘 |
| `t3-env.json` | **通道登记**：客机 environmentId + 端口 |

---

## 2. 通道登记文件 `t3-env.json`

放在 VM 目录（和 `start.sh` 同级），由 `templates/t3-env.json.tmpl` 复制后填写：

```json
{
  "environmentId": "87db39e2-057f-4689-ae98-2e23eaa2dd53",
  "label": "WIN11-PRO",
  "guestT3Port": 3773,
  "hostPort": 13443
}
```

读不到文件时，用 `t3_environment_links` 列出已连接环境，按 `label` 匹配 `environmentId`：

```json
{ "environmentId": "80fc71ac-...", "links": [ { "environmentId": "87db39e2-...", "label": "WIN11-PRO", "status": "unreachable", "access": "full-access" } ] }
```

`status` 不是 `reachable` → 走第 4 节自举。

---

## 3. 派活（正常情况）

用 `delegate_task`，`target.environmentId` 指向客机：

| 参数 | 取值 | 注意 |
|---|---|---|
| `environmentId` | 客机的 environmentId | 必填 |
| `providerInstanceId` | 客机环境提供的驱动，如 `codex` | 先 `orchestrator_capabilities` |
| `model` | **客机环境实际提供的**模型 id，如 `MiniMax-M3.1-Flash` | 不要抄宿主的 `ccs-minimax-3/...` |
| `projectId` | 客机上的工程 id | 只跑命令时用客机默认工程 |
| `mode` | `wait`（要结果）/ `async` | |
| `role` | `general` / `implementation` | |

task 正文模板：

```
【Windows 11 客机】请在虚拟机里完成：<用户原始指令，原样转述>

要求：
1. 先摸清环境（Windows 版本、是否有 winget / choco / PowerShell 7），再动手
2. 只做用户要求的事；要改系统配置或装驱动，先说明
3. 装完 / 跑完给出真实输出（版本号、路径、报错原文），不要只回一句"已完成"
4. 需要管理员权限时用 Start-Process -Verb RunAs 或计划任务，不要依赖图形界面点确认
5. 不要重启、不要注销、不要锁屏——用户可能正在用这台机器的 RDP
6. 完成后回报：做了什么、结果、遗留问题
```

第 5 条很重要：客机 agent 也不知道人在不在用这台机器，别替人做主重启。

### 常见指令怎么派

| 用户说 | 追加要求 |
|---|---|
| "在虚拟机里装 git" | `winget install --id Git.Git -e --source winget`，装完 `git --version` |
| "在虚拟机里装 cc-switch" | 先确认 Node 版本与 npm 是否可用，装完跑一次 `--version` |
| "看看虚拟机里有什么程序" | 列 `winget list` / 已安装目录，输出精简列表 |
| "在虚拟机里跑这个脚本" | 说明脚本路径与期望输出，回报退出码与 stdout/stderr 末尾 |

---

## 4. 通道自举

### 4.1 判定是否通

```bash
curl -s -o /dev/null -w '%{http_code}\n' --max-time 5 http://127.0.0.1:<hostPort>/
```

- `000`：不通。
- 区分两种 000：
  - **Connection reset**（RST）= 客机该端口没人监听 → T3 没绑 0.0.0.0，或 T3 没跑。
  - **超时** = 客机防火墙丢包。

```python
import socket
s=socket.socket(); s.settimeout(6)
s.connect(("127.0.0.1", 13443)); s.sendall(b"GET / HTTP/1.0\r\n\r\n")
try: print(s.recv(100))
except Exception as e: print(type(e).__name__)   # ConnectionResetError → 没人监听
```

### 4.2 首次建立通道（从零连上）

1. **宿主**：QEMU 启动参数里加端口转发
   ```
   -netdev user,id=net0,hostfwd=tcp:127.0.0.1:13390-:3389,hostfwd=tcp:127.0.0.1:13443-:3773
   ```
   （`13390` 给人类用 RDP，`13443` 给 T3 通道用）

2. **宿主**：生成配对码
   ```bash
   t3 pair --ttl 1h --label "WIN11-PRO"
   ```
   有效期默认 5 分钟，按需加 `--ttl`。

3. **客机**：连宿主。T3 的 link **只允许 loopback 或 Tailscale 地址走明文 http**，而宿主在客机眼里是 NAT 网关 `10.0.2.2`（SLIRP），所以要先在客机做一次本地转发把它变成 loopback：
   ```powershell
   # 客机上：监听 127.0.0.1:3774 → 宿主 10.0.2.2:3773
   ```
   再执行：
   ```powershell
   t3 environment link http://127.0.0.1:3774 --pairing-code <配对码> --access full-access
   # → Linked <宿主label> (<environmentId>) with full-access
   ```
   客机里的这个转发要做成**登录触发的计划任务**（普通用户没有开机触发的权限）。

4. **宿主**：验证
   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:13443/
   ```

5. 客机还需要**监听 0.0.0.0:3773**（否则宿主这边连不上）：
   - 客机 T3 设置里打开「局域网访问 / Local network access」并重启 T3；**或**
   - 客机管理员 PowerShell：
     ```powershell
     netsh interface portproxy add v4tov4 listenport=3773 listenaddress=0.0.0.0 connectport=3773 connectaddress=127.0.0.1
     ```

6. 把客机的 environmentId 写进 `<vmdir>/t3-env.json`。

### 4.3 通道断了（已连过，突然不通）

按顺序排查：

| 现象 | 判断 | 处理 |
|---|---|---|
| 宿主 `curl 13443` → RST | 客机 T3 没在监听（或只绑了 loopback） | 让用户在客机开「局域网访问」或跑 portproxy；确认 T3 在跑 |
| 宿主 `curl 13443` → 超时 | 客机防火墙 | 客机放行 3773 |
| 客机里 `t3 environment list` 看不到宿主 | 客机的转发/配对掉了 | 客机重新跑一次 `t3 environment link`（配对码要重新生成） |
| `delegate_task` 报 "did not answer at http://127.0.0.1:<hostPort>" | 同上，可达性探测没过 | 同上 |

> 所有 `delegate_task` / `t3_thread_send`（带 environmentId）都会先探测这个地址，**不通就直接失败，不会重试**——不要反复重派，先修通道。

---

## 5. 长期加固：QMP `guest-exec`（推荐装上）

客机装 `qemu-guest-agent` 后，宿主可以**完全不经过 T3 和图形界面**直接在客机执行命令：

```bash
# QEMU 启动参数加：
# -chardev socket,id=char0,path=/tmp/qga.sock,server=on,wait=off \
# -device virtio-serial -device virtserialport,chardev=char0,name=org.qemu.guest_agent.0
```

```python
import socket, json
s = socket.socket(socket.AF_UNIX); s.connect("/tmp/qga.sock")
s.recv(4096)                                    # 握手
cmd = {"execute": "guest-exec", "arguments": {
    "path": "C:\\Windows\\System32\\cmd.exe",
    "arg": ["/c", "ver"],
    "capture-output": True}}
s.sendall(json.dumps(cmd).encode() + b"\r\n")
print(s.recv(65536).decode(errors="replace"))
```

优点：
- 纯 hypervisor 通道，**不碰任何图形会话**，用户 RDP 永不掉线；
- 不依赖客机的 T3 是否开着、是否开了局域网访问；
- 客机 T3 崩了也能救。

客机侧安装（Windows）：装 QEMU Windows 包里的 `qemu-ga.msi`（`msiexec /i qemu-ga.msi /qn`），服务 `QEMU Guest Agent` 设为自动启动。

---

## 6. 汇报给用户

客机 agent 回来后，向用户汇报：

1. 做了什么（对应他哪句话）
2. 真实结果（版本号 / 输出 / 报错原文），不要转述成"已完成"
3. 通道用过哪条（T3 环境通道 / QMP）
4. 若中途需要用户动作，说清楚"在哪台机器上做什么"，一步一条

---

## 7. 宿主 → 客机投递文件（装包、脚本、补丁）

客机能通过 SLIRP 访问宿主：`10.0.2.2:<宿主端口>` → 宿主 `127.0.0.1:<同端口>`。

宿主侧（用 systemd 起，别用 `nohup &`，见坑 #36）：

```bash
mkdir -p /tmp/t3fix && cp vc_redist.x64.exe /tmp/t3fix/
systemd-run --user --unit=t3fix-http --property=Restart=always --collect \
  /usr/bin/python3 -m http.server 8080 --bind 127.0.0.1 --directory /tmp/t3fix
```

客机侧（交给客机 agent 执行即可）：

```powershell
Invoke-WebRequest http://10.0.2.2:8080/vc_redist.x64.exe -OutFile $env:TEMP\vc_redist.x64.exe
```

配合 T3 环境通道，完整的"宿主给客机装东西"链路是：
**宿主备文件 → HTTP 服务 → delegate_task 让客机 agent 下载并安装 → agent 回报真实输出**。
全程不碰 RDP/VNC，用户的会话不受影响。
