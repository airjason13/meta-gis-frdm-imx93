#!/bin/sh

modprobe moal mod_para=nxp/wifi_mod_para.conf

# 等待 moal 完成 SDIO probe 並建立 uap0 介面與有效 MAC (最多等 15 秒，避免剛開機 module 尚未 probe 完成)
RETRY=0
UAP0_MAC=""
while [ "$RETRY" -lt 15 ]; do
    if [ -f /sys/class/net/uap0/address ]; then
        UAP0_MAC=$(tr -d '\r\n' < /sys/class/net/uap0/address)
        if [ -n "$UAP0_MAC" ] && [ "$UAP0_MAC" != "00:00:00:00:00:00" ]; then
            break
        fi
    fi
    sleep 1
    RETRY=$((RETRY + 1))
done

# 若逾時仍未取得有效 uap0 MAC，退出讓 systemd (Restart=always) 重新嘗試
if [ -z "$UAP0_MAC" ] || [ "$UAP0_MAC" = "00:00:00:00:00:00" ]; then
    echo "hostapd_uap0: uap0 interface/MAC not ready after ${RETRY}s, retrying via systemd" >&2
    exit 1
fi

# 保留原本穩定延遲，等 moal 與系統初始化完成後再設定 uap0 IP 與啟動 udhcpd
sleep 2
ifconfig uap0 up

ifconfig uap0 192.168.1.2


killall udhcpd
sleep 1
udhcpd /etc/uap0_udhcpd.conf
sleep 1

# 讀取編譯時儲存的日期 (MMDD；亦相容舊版 8 碼 MMDDhhmm，僅取前 4 碼月日)
if [ -f /etc/build_timestamp ]; then
    BUILD_DATE=$(tr -d '\r\n' < /etc/build_timestamp | cut -c1-4)
else
    BUILD_DATE=$(sed -n 's/^ssid=GiS_AR_[A-Za-z]*\([0-9]\{4\}\).*/\1/p' /etc/uap0_hostapd.conf)
fi

# 讀取客製 SSID 尾碼 (例如客戶 Demo 機可於 /etc/uap0_ssid_suffix 寫入 _CE01；無此檔則留空)
CUSTOM_SUFFIX=""
if [ -f /etc/uap0_ssid_suffix ]; then
    CUSTOM_SUFFIX=$(head -n 1 /etc/uap0_ssid_suffix | tr -d '\r\n' | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
fi

# 取得 uap0 MAC 位址最後 4 碼 (大寫 Hex)，取代原本的 HHMM 避免多機重複
MAC_SUFFIX=$(sed 's/://g; s/.*\(....\)$/\1/' /sys/class/net/uap0/address | tr -d '\r\n' | tr 'a-f' 'A-F')

# 組合預期 SSID: GiS_AR_[光機代號]<MMDD><MAC後4碼><客製尾碼>
# 比對 /etc/uap0_hostapd.conf 目前定義的 SSID，不相符時 (例如首次開機、換板、或增改客製尾碼)
# 才更新 uap0_hostapd.conf 並執行 sync 確保寫入落盤
if [ -n "$MAC_SUFFIX" ]; then
    SUFFIX="${BUILD_DATE}${MAC_SUFFIX}${CUSTOM_SUFFIX}"
    if [ -e /dev/jbd4040 ]; then
        SSID_NAME="GiS_AR_B${SUFFIX}"
    elif [ -e /dev/jbd4020 ]; then
        SSID_NAME="GiS_AR_A${SUFFIX}"
    else
        SSID_NAME="GiS_AR_${SUFFIX}"
    fi

    CURRENT_SSID=$(sed -n 's/^ssid=//p' /etc/uap0_hostapd.conf | head -n 1 | tr -d '\r\n')
    if [ "$CURRENT_SSID" != "$SSID_NAME" ]; then
        sed -i "s|^ssid=.*|ssid=${SSID_NAME}|" /etc/uap0_hostapd.conf
        sync
    fi
fi

killall hostapd
sleep 1
hostapd /etc/uap0_hostapd.conf

