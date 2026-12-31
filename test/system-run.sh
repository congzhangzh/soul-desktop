#!/bin/bash
# One system of .github/workflows/systems.yml: its container, then the tests. All of them run, also after a red one.
#   test/system-run.sh DIST OUT IMAGE [what the system lacks, one line each, as "soul doctor" names it]
# With something lacking, only system-part.sh runs. ENGINE=podman uses podman in place of docker.
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); engine=${ENGINE:-docker}; dist=$1 out=$2 image=$3; mkdir -p "$out"
"$engine" build -t soul-system --build-arg "IMAGE=$image" -f "$here/test/system.Containerfile" "$here/test" > "$out/image.log" 2>&1 ||
    { tail -40 "$out/image.log"; echo "the container of $image could not be made"; exit 1; }
grep -E '^(== |MISSING|#.* (== |MISSING ))' "$out/image.log" | sort -u
red=(); green=()
run() {     # run NAME SCRIPT WORDS...
    local name=$1; shift; mkdir -p "$out/$name"
    echo "::group::$name"
    if timeout 300 "$engine" run --rm --init --network none -v "$dist:/dist:ro" -v "$here:/soul:ro" -v "$out/$name:/out" \
        soul-system bash "$@" 2>&1 | tee "$out/$name/log"; then green+=("$name"); else red+=("$name"); fi
    echo "::endgroup::"
}
if [ -n "${4:-}" ]; then
    mapfile -t lacks <<< "$4"
    run part /soul/test/system-part.sh "${lacks[@]}"
else
    run smoke /soul/test/smoke.sh
    for suite in clicks tiling titlebar recorders desks menus logout; do run $suite /soul/test/smoke.sh $suite; done
fi
echo "green: ${green[*]:-none}"
grep -h '^FAIL' "$out"/*/log
[ ${#red[@]} = 0 ] || { echo "red: ${red[*]}"; exit 1; }
