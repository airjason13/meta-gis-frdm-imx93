SUMMARY = "NERV Evangelion Tactical I3C Bus Diagnostic Terminal"
DESCRIPTION = "Python3 and PyQt5 GUI stress testing application for i.MX93 and STM32 I3C communication in Neon Genesis Evangelion style"
LICENSE = "CLOSED"

FILESEXTRAPATHS:append := "${THISDIR}/files"

SRC_URI += " \
    file://eva-i3c-test \
    file://run_eva_i3c_test.sh \
    file://eva-i3c-test.desktop \
"

S = "${WORKDIR}"

do_install() {
    install -d ${D}${bindir}
    install -m 0755 ${S}/run_eva_i3c_test.sh ${D}${bindir}/run_eva_i3c_test.sh
    ln -sf run_eva_i3c_test.sh ${D}${bindir}/eva-i3c-test

    install -d ${D}/root/eva-i3c-test
    cp -r ${S}/eva-i3c-test/* ${D}/root/eva-i3c-test/

    install -d ${D}${datadir}/applications
    install -m 0644 ${S}/eva-i3c-test.desktop ${D}${datadir}/applications/eva-i3c-test.desktop
}

FILES:${PN} += " \
    ${bindir}/* \
    /root/eva-i3c-test \
    ${datadir}/applications/* \
"

RDEPENDS:${PN} += " \
    python3-core \
    python3-pyqt5 \
"
