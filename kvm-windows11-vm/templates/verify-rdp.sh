#!/bin/bash
# 用真实 RDP 认证验证账号密码：./verify-rdp.sh <端口> <用户> <密码>
PORT="${1:?端口}"; USR="${2:?用户}"; PWD="${3:?密码}"
docker run --rm --network host ubuntu:24.04 bash -c "
apt-get update -qq >/dev/null 2>&1 &&
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq freerdp2-x11 xvfb >/dev/null 2>&1 &&
timeout 30 xvfb-run -a xfreerdp /v:127.0.0.1:$PORT /u:'$USR' /p:'$PWD' +auth-only /cert:ignore 2>&1 |
grep -oE 'exit status [01]|STATUS_LOGON_FAILURE|ERRCONNECT_[A-Z_]+' | tail -3"
