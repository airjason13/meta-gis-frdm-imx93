SUMMARY = "GIS ELSFP Host Switch Tactical Controller Simulator"
DESCRIPTION = "Python3 and PyQt5 CMIS 5.4 / OIF-ELSFP-IA-01.0 Host Switch Simulator supporting MIPI I3C (3.0MHz SDR) and Legacy I2C (400kHz) dual-mode handover and telemetry on NXP i.MX93"
LICENSE = "CLOSED"

FILESEXTRAPATHS:append := "${THISDIR}/files"

SRC_URI += " \
    file://gis-elsfp-simulator \
    file://run_gis_elsfp_simulator.sh \
    file://gis-elsfp-simulator.desktop \
"

S = "${WORKDIR}"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -d ${D}${bindir}
    install -m 0755 ${S}/run_gis_elsfp_simulator.sh ${D}${bindir}/run_gis_elsfp_simulator.sh
    ln -sf run_gis_elsfp_simulator.sh ${D}${bindir}/gis-elsfp-simulator

    install -d ${D}/root/gis-elsfp-simulator
    cp -r --no-preserve=ownership ${S}/gis-elsfp-simulator/* ${D}/root/gis-elsfp-simulator/
    install -d ${D}/root/gis-elsfp-simulator/logs
    install -d ${D}/root/gis-elsfp-simulator/configs
    install -d ${D}/root/gis-elsfp-simulator/dumps

    install -d ${D}${datadir}/applications
    install -m 0644 ${S}/gis-elsfp-simulator.desktop ${D}${datadir}/applications/gis-elsfp-simulator.desktop
}

FILES:${PN} += " \
    ${bindir}/* \
    /root/gis-elsfp-simulator \
    ${datadir}/applications/* \
"

RDEPENDS:${PN} += " \
    python3-core \
    python3-pyqt5 \
    python3-logging \
    python3-json \
    python3-datetime \
    python3-io \
    i3c-tool \
"
