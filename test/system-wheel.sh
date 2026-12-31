#!/bin/bash
# The core and the wheel for this machine's own processor, for .github/workflows/systems.yml: test/system-wheel.sh DIST
# hatch_build.py names every wheel x86_64. The released one is, so here the name follows what the core really is.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); dist=$1; core=$here/dist/core
mkdir -p "$core" "$here/dist/sources" "$dist"
docker run --rm -v "$here:/soul:ro" -v "$core:/out" -v "$here/dist/sources:/sources" \
    "quay.io/pypa/manylinux_2_34_$(uname -m)" /soul/packaging/core.sh
SOUL_CORE_DIR=$core uv build --wheel -o "$dist"
case $(LC_ALL=C readelf -h "$core/libsoul.so" | sed -n 's/^ *Machine: *//p') in
    *X86-64) ;;
    AArch64) uvx --from wheel==0.45.1 wheel tags --remove --platform-tag manylinux_2_34_aarch64 "$dist"/*.whl ;;
    *) echo "a core for a processor that has no name here"; exit 1 ;;
esac
ls -l "$dist"
