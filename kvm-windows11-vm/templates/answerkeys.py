#!/usr/bin/env python3
"""安装期间自动应答 Windows 11 25H2 新 Setup UI 的模态框：
「你确定要退出吗?」→ 按「否」(alt-n) 让安装继续（按「是」= 中止安装！）。
同时兼顾 OVMF 的 Press any key（autokey.py 负责）。
"""
import socket, time, os
DIR = os.path.dirname(os.path.abspath(__file__))
MON = os.path.join(DIR, "monitor.sock")
def send(s, key):
    try: s.sendall(("sendkey %s\n" % key).encode())
    except OSError: pass
s = socket.socket(socket.AF_UNIX); s.settimeout(3); s.connect(MON)
end = time.time() + 45 * 60
while time.time() < end:
    send(s, "alt-n")
    time.sleep(3)
