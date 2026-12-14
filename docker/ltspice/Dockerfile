# Optional LTspice test image for ltspice-pdk. Built locally by
# scripts/test-in-docker.sh --ltspice; never pushed or published.
#
# The build downloads the LTspice installer from analog.com and unpacks it
# inside the image. Analog Devices' licence does not allow redistributing
# LTspice, so do not push this image to a registry, and do not commit anything
# extracted from it. LTSPICE_SHA256 pins the installer when set; the hash of
# the downloaded file is always recorded in /opt/ltspice/installer.sha256.
FROM debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e

RUN dpkg --add-architecture i386 \
 && apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      wine wine64 xvfb xauth msitools ca-certificates curl git python3 \
 && rm -rf /var/lib/apt/lists/*

ENV WINEDEBUG=-all WINEPREFIX=/opt/wine WINEDLLOVERRIDES="winedbg.exe=d;mscoree=d;mshtml=d"

ARG LTSPICE_URL=https://ltspice.analog.com/software/LTspice64.msi
ARG LTSPICE_SHA256=
COPY install_ltspice.py /opt/ltspice/install_ltspice.py
RUN mkdir -p /opt/ltspice \
 && curl -fsSL -o /tmp/LTspice64.msi "$LTSPICE_URL" \
 && if [ -n "$LTSPICE_SHA256" ]; then echo "$LTSPICE_SHA256  /tmp/LTspice64.msi" | sha256sum -c -; fi \
 && sha256sum /tmp/LTspice64.msi | cut -d' ' -f1 > /opt/ltspice/installer.sha256 \
 && wineboot -i >/dev/null 2>&1 || true \
 && msiextract -C /tmp/msi /tmp/LTspice64.msi >/dev/null \
 && python3 /opt/ltspice/install_ltspice.py /tmp/msi /opt/wine \
 && rm -rf /tmp/LTspice64.msi /tmp/msi

# Runs as root: the Wine prefix belongs to root. scripts/test-in-docker.sh
# passes HOST_UID/HOST_GID so the reports are handed back to the caller.
CMD ["bash"]
