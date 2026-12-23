#!/usr/bin/env python3
"""生成 1.44MB FAT12 软盘镜像，内含 autounattend.xml
Windows Setup 启动时自动搜索 A: 盘根目录的 Autounattend.xml。
用 pyfatfs 写入文件以保证 VFAT 长文件名(LFN)条目完全合规。
"""
import sys, os
from pyfatfs.PyFat import PyFat
from pyfatfs.PyFatFS import PyFatFS

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.getcwd(), "autounattend.xml")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.getcwd(), "answer.img")
LONGFN = "autounattend.xml"
data = open(SRC, "rb").read()

if os.path.exists(OUT):
    os.remove(OUT)
open(OUT, "wb").close()   # mkfs 以 'rb+' 打开，文件需先存在

pf = PyFat()
pf.mkfs(OUT, PyFat.FAT_TYPE_FAT12, size=1474560, label="WIN11ANSWER", media_type=0xF0)
pf.close()

with PyFatFS(filename=OUT) as fs:
    fs.writebytes("/" + LONGFN, data)

# 回读校验
with PyFatFS(filename=OUT) as fs:
    names = fs.listdir("/")
    got = fs.getbytes("/" + LONGFN)
    assert names == [LONGFN], f"根目录异常: {names}"
    assert got == data, "内容不一致"
    print(f"✓ {OUT} ({os.path.getsize(OUT)} 字节) 根目录={names} 文件={len(got)} 字节 内容一致")
