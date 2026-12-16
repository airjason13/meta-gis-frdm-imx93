# Copyright (C) 2015 Freescale Semiconductor
# Copyright 2017-2021 NXP
# Released under the MIT license (see COPYING.MIT for the terms)

require recipes-fsl/images/imx-image-multimedia.bb

# inherit populate_sdk_qt6

CONFLICT_DISTRO_FEATURES = "directfb"

IMAGE_BOOT_FILES:append = " imx93-gis-frdm-dsi.dtb \
                            imx93-gis-frdm-jbd4020.dtb \
                            imx93-gis-frdm.dtb \
                            imx93-gis-frdm-neo.dtb \
                            imx93-gis-sdmb.dtb \
                            imx93-gis-sdmb-jbd4020.dtb \
                            imx93-gis-sdmb-jbd4040.dtb \
                            imx93-gis-sdmb-jbd4040-30Hz.dtb \
                            imx93-gis-sdmb-jbd4040-60Hz.dtb \
                            imx93-gis-sdmb-jbd4040-test.dtb \
                            imx93-gis-sdmb-jbd4040-neo.dtb \
                            imx93-gis-frdm-jbd4040.dtb \
                            imx93-gis-frdm-jbd4040-160.dtb \
                            imx93-gis-sdmb-jbd2520.dtb \
                           "
SYSTEMD_AUTO_ENABLE:pn-psplash-systemd = " disable "
SYSTEMD_AUTO_ENABLE:pn-psplash-default = " disable "
SYSTEMD_AUTO_ENABLE:pn-psplash-start = " disable "
SYSTEMD_AUTO_ENABLE:pn-psplash = " disable "


IMAGE_INSTALL_REMOVE += " \
     psplash \
"

IMAGE_INSTALL += " \
    curl \
    packagegroup-imx-ml \
    tzdata \
    ${IMAGE_INSTALL_OPENCV} \
    ${IMAGE_INSTALL_PARSEC} \
    ${IMAGE_INSTALL_PKCS11TOOL} \
    packagegroup-gis-fonts \
    packagegroup-gis-packages \
    pipewire-spa-plugins-bluez5 \
    libwebp \
    webp-pixbuf-loader \
    gdk-pixbuf \
    fontconfig \
"


CORE_IMAGE_EXTRA_INSTALL += " \
    packagegroup-core-full-cmdline \
    packagegroup-tools-bluetooth \
    packagegroup-fsl-tools-audio \
    packagegroup-fsl-tools-gpu \
    packagegroup-fsl-tools-gpu-external \
    packagegroup-fsl-tools-testapps \
    packagegroup-fsl-tools-benchmark \
    packagegroup-imx-isp \
    packagegroup-imx-security \
    packagegroup-fsl-gstreamer1.0 \
    packagegroup-fsl-gstreamer1.0-full \
    firmwared \
    ${@bb.utils.contains('DISTRO_FEATURES', 'x11 wayland', 'weston-xwayland xterm', '', d)} \
    ${V2X_PKGS} \
    ${DOCKER} \
    ${G2D_SAMPLES} \
"


IMAGE_INSTALL_OPENCV              = ""
IMAGE_INSTALL_OPENCV:imxgpu       = "${IMAGE_INSTALL_OPENCV_PKGS}"
IMAGE_INSTALL_OPENCV:mx93-nxp-bsp = "${IMAGE_INSTALL_OPENCV_PKGS}"
IMAGE_INSTALL_OPENCV_PKGS = " \
    opencv-apps \
    opencv-samples \
    python3-opencv"

IMAGE_INSTALL_PARSEC = " \
    packagegroup-security-tpm2 \
    packagegroup-security-parsec \
    swtpm \
    softhsm \
    os-release \
    ${@bb.utils.contains('MACHINE_FEATURES', 'optee', 'optee-client optee-os', '', d)}"

IMAGE_INSTALL_PKCS11TOOL = ""
IMAGE_INSTALL_PKCS11TOOL:mx8-nxp-bsp = "opensc pkcs11-provider"
IMAGE_INSTALL_PKCS11TOOL:mx9-nxp-bsp = "opensc pkcs11-provider"

# 每次編譯動態取得當前編譯日期 (月日: MMDD)，搭配開機時 hostapd_uap0.sh 附加 uap0 MAC 後 4 碼組成 SSID
BUILD_TIMESTAMP_SSID = "${@time.strftime('%m%d', time.localtime())}"

update_uap0_ssid() {
    CONF_FILE="${IMAGE_ROOTFS}/etc/uap0_hostapd.conf"
    if [ -f "$CONF_FILE" ]; then
        sed -i "s/^ssid=.*/ssid=GiS_AR_${BUILD_TIMESTAMP_SSID}/" "$CONF_FILE"
        echo "${BUILD_TIMESTAMP_SSID}" > ${IMAGE_ROOTFS}/etc/build_timestamp
        bbnote "Initialized uap0 SSID base to GiS_AR_${BUILD_TIMESTAMP_SSID} and saved /etc/build_timestamp (MMDD)"
    fi
}

ROOTFS_POSTPROCESS_COMMAND += "update_uap0_ssid; "
