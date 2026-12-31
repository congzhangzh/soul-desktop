# Any Linux with the packages Soul needs: --build-arg IMAGE=docker.io/library/debian:12
ARG IMAGE
FROM ${IMAGE}
COPY system.sh /system.sh
RUN bash /system.sh
