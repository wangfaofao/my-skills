#!/usr/bin/env python3
"""OVMF 引导 UEFI 光驱时会提示 'Press any key to boot from CD or DVD'，
该提示只有约 2 秒等待窗口，超时则引导失败并转入 PXE。
本脚本监听串口日志，检测到提示后立刻连发回车键覆盖该窗口。
"""
import socket, time, os, sys

DIR = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(DIR, "serial.log")
MON = os.path.join(DIR, "monitor.sock")
DEBUG = os.path.join(DIR, "autokey.log")
PROMPT = b"Press any key to boot from CD"

def dbg(msg):
    try:
        with open(DEBUG, "a") as f:
            f.write("[%s] %s\n" % (time.strftime("%H:%M:%S"), msg))
    except Exception:
        pass

def connect():
    for _ in range(80):
        try:
            s = socket.socket(socket.AF_UNIX); s.settimeout(3); s.connect(MON); return s
        except OSError:
            time.sleep(0.2)
    return None

def send(s, n=1, gap=0.2):
    ok = 0
    for _ in range(n):
        try:
            s.sendall(b"sendkey ret\n"); ok += 1
        except OSError as e:
            dbg("send failed: %s" % e); return ok
        time.sleep(gap)
    return ok

def main():
    s = connect()
    if s is None:
        dbg("无法连接 monitor socket"); return 1
    dbg("已连接 monitor")
    deadline = time.time() + 150
    fallback_next = time.time() + 5
    while time.time() < deadline:
        try:
            with open(LOG, "rb") as f:
                f.seek(0, os.SEEK_END); size = f.tell()
                f.seek(max(0, size - 800))
                if PROMPT in f.read():
                    n = send(s, 14, 0.15)
                    dbg("检测到提示，已发 %d 次按键" % n)
                    time.sleep(3)
                    break
        except OSError:
            pass
        if time.time() >= fallback_next:
            send(s, 1, 0)
            fallback_next = time.time() + 1.5
        time.sleep(0.08)
    s.close()
    return 0

if __name__ == "__main__":
    sys.exit(main())
