# Copyright (C) 2015 Freescale Semiconductor
# Copyright 2017-2021 NXP
# Released under the MIT license (see COPYING.MIT for the terms)
#
# GIS ELSFP Host Image
# Based on gis-image-full.bb:
#   - Excluded AR Glasses apps (arglassesdemo, lightengineapp, armessageserver, arsysapp)
#   - Added ELSFP / I3C host tools (eva-i3c-test, gis-elsfp-simulator)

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
                           "
SYSTEMD_AUTO_ENABLE:pn-psplash-systemd = " disable "
SYSTEMD_AUTO_ENABLE:pn-psplash-default = " disable "
SYSTEMD_AUTO_ENABLE:pn-psplash-start = " disable "
SYSTEMD_AUTO_ENABLE:pn-psplash = " disable "


IMAGE_INSTALL_REMOVE += " \
     psplash \
"

# Expanded from packagegroup-gis-packages.bb without AR apps
# (removed: arglassesdemo, armessageserver, lightengineapp, arsysapp)
# so gis-image-full.bb and packagegroup-gis-packages.bb remain untouched
# and do_rootfs has no unmet RDEPENDS conflicts.
GIS_ELSFP_HOST_PACKAGES = " \
    lua \
    swupdate \
    swupdate-www \
    swupdate-progress \
    swupdate-client \
    swupdate-tools-ipc \
    dtc \
    u-boot-fw-utils \
    htop \
    atop \
    gstreamer1.0-python \
    libgpiod-dev \
    python3-gpiod \
    hostapd-uap0 \
    v-gpio-detect \
    v-gpio-pulse \
    python3-pyqt5 \
    qtimageformats \
    qtmultimedia \
    qtquickcontrols \
    qtquickcontrols2 \
    qtdeclarative \
    qtgraphicaleffects \
    qtbase \
    qtquick3d \
    qt5ledscreen \
    vim \
    tree \
    libubootenvgis \
    ffmpeg \
    git \
    ninja \
    android-tools \
    python3-flask \
    python3-ffmpy \
    python3-qasync \
    python3-pycairo \
    python3-pyaudio \
    python3-smbus2 \
    flaskmediafilemanager \
    gisdemos \
    wifi-connect-mlan0 \
    alsa-dev \
    alsa-utils \
    alsa-tools \
    alsa-plugins \
    imx-alsa-plugins \
    alsa-state \
    libeigen-dev \
    wget \
    lsof \
    wireshark \
    ttf-dejavu-sans \
    ttf-dejavu-sans-mono \
    ttf-dejavu-sans-condensed \
    ttf-dejavu-serif \
    ttf-dejavu-serif-condensed \
    ttf-dejavu-mathtexgyre \
    fontconfig-utils \
    bluez5 \
    bluez-tools \
    python3-dbus \
    python3-pygobject \
    python3-netclient \
    python3-netserver \
    python3-io \
    python3-datetime \
    python3-logging \
    python3-asyncio \
    pipewire \
    wireplumber \
    pipewire-media-session \
    i3c-tool \
    eva-i3c-test \
    gis-elsfp-simulator \
"

IMAGE_INSTALL += " \
    curl \
    packagegroup-imx-ml \
    tzdata \
    ${IMAGE_INSTALL_OPENCV} \
    ${IMAGE_INSTALL_PARSEC} \
    ${IMAGE_INSTALL_PKCS11TOOL} \
    packagegroup-gis-fonts \
    ${GIS_ELSFP_HOST_PACKAGES} \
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

# 每次編譯動態取得當前時間戳記 (月日小時分: MMDDhhmm，24小時制)
BUILD_TIMESTAMP_SSID = "${@time.strftime('%m%d%H%M', time.localtime())}"

update_uap0_ssid() {
    CONF_FILE="${IMAGE_ROOTFS}/etc/uap0_hostapd.conf"
    if [ -f "$CONF_FILE" ]; then
        sed -i "s/^ssid=.*/ssid=GiS_AR_${BUILD_TIMESTAMP_SSID}/" "$CONF_FILE"
        echo "${BUILD_TIMESTAMP_SSID}" > ${IMAGE_ROOTFS}/etc/build_timestamp
        bbnote "Initialized uap0 SSID to GiS_AR_${BUILD_TIMESTAMP_SSID} and saved /etc/build_timestamp"
    fi
}

ROOTFS_POSTPROCESS_COMMAND += "update_uap0_ssid; "
