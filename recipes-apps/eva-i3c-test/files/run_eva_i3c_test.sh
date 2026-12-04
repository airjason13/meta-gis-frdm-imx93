#!/bin/sh

export DISPLAY="${DISPLAY:-:0}"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"
export XDG_RUNTIME_DIR="/run/user/0"

if [ -d "/root/eva-i3c-test" ]; then
    cd /root/eva-i3c-test
elif [ -d "/home/root/eva-i3c-test" ]; then
    cd /home/root/eva-i3c-test
elif [ -d "/usr/share/eva-i3c-test" ]; then
    cd /usr/share/eva-i3c-test
fi

exec python3 main.py "$@"
