# Debian testing on a processor that Soul has no package for: the core is built there, with Debian's own wlroots
FROM docker.io/library/debian:testing
COPY system.sh /system.sh
RUN bash /system.sh && apt-get install -y -q --no-install-recommends \
    gcc libc6-dev ccache pkgconf libwlroots-0.20-dev libwayland-dev wayland-protocols libxkbcommon-dev libpixman-1-dev libxcb1-dev
