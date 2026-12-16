#!/bin/sh

export DISPLAY=:0

cd /root/pyMessageServer/
exec python3 armessageserver.py
