#!/usr/bin/env python3
"""通过 QEMU monitor 的 sendkey 向客户机输入文本"""
import os, socket, sys, time
MON=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'monitor.sock')
SHIFT={'!':'1','@':'2','#':'3','$':'4','%':'5','^':'6','&':'7','*':'8','(':'9',')':'0','_':'-','+':'=','{':'[','}':']','|':'\\',':':';','"':"'",'<':',','>':'.','?':'/','~':'`'}
def key(sock, name, hold=None):
    if hold: sock.sendall(('sendkey %s-%s\n' % (hold, name)).encode())
    else:    sock.sendall(('sendkey %s\n' % name).encode())
    time.sleep(0.05)
def main(text):
    s=socket.socket(socket.AF_UNIX); s.settimeout(3); s.connect(MON)
    time.sleep(0.2)
    for ch in text:
        if ch==' ':
            key(s,'spc')
        elif ch.isupper():
            key(s, ch.lower(), 'shift')
        elif ch in SHIFT:
            key(s, SHIFT[ch], 'shift')
        else:
            key(s, ch)
        time.sleep(0.03)
    time.sleep(0.3); s.close()
if __name__=='__main__':
    main(sys.argv[1])
