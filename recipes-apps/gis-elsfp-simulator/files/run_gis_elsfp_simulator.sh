#!/bin/sh

export DISPLAY="${DISPLAY:-:0}"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/0}"

if [ -d "/root/gis-elsfp-simulator" ]; then
    cd /root/gis-elsfp-simulator
elif [ -d "/home/root/gis-elsfp-simulator" ]; then
    cd /home/root/gis-elsfp-simulator
elif [ -d "/usr/share/gis-elsfp-simulator" ]; then
    cd /usr/share/gis-elsfp-simulator
fi

exec python3 main.py "$@"
