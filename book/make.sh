#!/bin/sh
# The book, in the container that holds its tools:  book/make.sh EDITION OUT [LANGUAGE...]      (ENGINE=podman for Podman)
set -eu
here=$(cd "$(dirname "$0")" && pwd); e=${ENGINE:-docker}; edition=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); shift 2; [ $# -gt 0 ] || set -- en ja fr zh-Hans zh-Hant
tools=soul-book:$(cat "$here/Containerfile" "$here/warm.tex" | sha256sum | cut -c1-12)
"$e" image inspect "$tools" > /dev/null 2>&1 || "$e" build -q --network host -t "$tools" -f "$here/Containerfile" "$here" > /dev/null
[ "$e" = docker ] && u="--user $(id -u):$(id -g)" || u=
"$e" run --rm $u --network none -v "$here/..":/repo:ro -v "$out":/out -w /repo/book "$tools" sh -euc '
  edition=$1; shift
  for l; do t=/out/tex.$l; mkdir -p "$t"; python3 facts.py "$t" "$edition"
    for i in 1 2 3; do TEXINPUTS=".:$t:" lualatex -interaction=nonstopmode -halt-on-error -output-directory="$t" -jobname=soul-desktop.$l "$l/book.tex" > "$t/run.txt" 2>&1 ||
      { grep -A8 "^!" "$t/run.txt"; exit 1; }; done
    cp "$t/soul-desktop.$l.pdf" /out/; done' sh "$edition" "$@"
