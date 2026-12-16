SUMMARY = "GIS AR Glasses volatile log capture and crash dump tools"
LICENSE = "CLOSED"

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI = " \
    file://gis-crash-dump \
    file://gis-dump-logs \
    file://gis-crash-dump@.service \
"

S = "${WORKDIR}"

do_install() {
    install -d ${D}${bindir}
    install -d ${D}${systemd_system_unitdir}

    install -m 0755 ${WORKDIR}/gis-crash-dump ${D}${bindir}/gis-crash-dump
    install -m 0755 ${WORKDIR}/gis-dump-logs ${D}${bindir}/gis-dump-logs
    install -m 0644 ${WORKDIR}/gis-crash-dump@.service ${D}${systemd_system_unitdir}/gis-crash-dump@.service
}

FILES:${PN} += " \
    ${bindir}/gis-crash-dump \
    ${bindir}/gis-dump-logs \
    ${systemd_system_unitdir}/gis-crash-dump@.service \
"

RDEPENDS:${PN} += "systemd"
