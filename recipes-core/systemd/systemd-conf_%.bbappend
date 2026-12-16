FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

SRC_URI += "file://10-gis-volatile.conf"

do_install:append() {
    install -D -m 0644 ${WORKDIR}/10-gis-volatile.conf ${D}${systemd_unitdir}/journald.conf.d/10-gis-volatile.conf
}
