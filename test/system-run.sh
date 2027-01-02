#!/bin/bash
# One system of .github/workflows/systems.yml: its container, then the tests. All of them run, also after a red one.
#   test/system-run.sh DIST OUT IMAGE [what the system lacks, one line each, as "soul doctor" names it]
# With something lacking, only system-part.sh runs, else that one too. ENGINE=podman uses podman in place of docker.
set -uo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); engine=${ENGINE:-docker}; dist=$1 out=$2 image=$3; mkdir -p "$out"
timeout 600 "$engine" build -t soul-system --build-arg "IMAGE=$image" -f "$here/test/system.Containerfile" "$here/test" > "$out/image.log" 2>&1 ||
    { tail -40 "$out/image.log"; echo "the container of $image could not be made"; exit 1; }
grep -E '^(== |MISSING|#.* (== |MISSING ))' "$out/image.log" | sort -u
run() {     # run NAME SCRIPT WORDS...
    local name=$1; shift; mkdir -p "$out/$name"
    timeout -k 10 200 "$engine" run --rm --init --network none -v "$dist:/dist:ro" -v "$here:/soul:ro" -v "$out/$name:/out" \
        soul-system bash "$@" > "$out/$name/log" 2>&1 && touch "$out/$name.green"
}
if [ -n "${4:-}" ]; then
    mapfile -t lacks <<< "$4"
    run part /soul/test/system-part.sh "${lacks[@]}"
else
    { run clicks /soul/test/smoke.sh clicks; run care /soul/test/smoke.sh care; } &         # three at a time
    { run smoke /soul/test/smoke.sh; for suite in tiling titlebar recorders sign; do run $suite /soul/test/smoke.sh $suite; done; } &
    run part /soul/test/system-part.sh ""        # it shows what a GTK program says when it does not open
    for suite in desks menus logout leave drag program; do run $suite /soul/test/smoke.sh $suite; done
    wait
fi
red=0
for log in "$out"/*/log; do
    name=$(basename "$(dirname "$log")"); word=green
    [ -e "$out/$name.green" ] || { word=RED; red=1; }
    echo "::group::$word $name: $(grep -c '^PASS' "$log") passed, $(grep -c '^FAIL' "$log") failed"; cat "$log"; echo "::endgroup::"
    [ $word = green ] || { grep '^FAIL\|^[A-Za-z]*Error' "$log" || echo "it stopped before its end"; }
done
exit $red
