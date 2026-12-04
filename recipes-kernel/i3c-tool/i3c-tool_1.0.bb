SUMMARY = "i.MX93 I3C Diagnostic and Control Out-of-tree Kernel Module"
DESCRIPTION = "Provides dynamic I3C bus configuration, low-speed DAA, RSTDAA, and sysfs SDR register access"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://COPYING;md5=e6a75371ba4d16749254a51215d13f97"

inherit module

SRC_URI = " \
    file://Makefile \
    file://i3c_tool.c \
    file://cpo-tool \
    file://COPYING \
"

S = "${WORKDIR}"

KERNEL_MODULE_AUTOLOAD += "i3c_tool"

do_install:append() {
    install -d ${D}${bindir}
    install -m 0755 ${S}/cpo-tool ${D}${bindir}/cpo-tool
}

FILES:${PN} += "${bindir}/cpo-tool"

RDEPENDS:${PN} += "bash"
