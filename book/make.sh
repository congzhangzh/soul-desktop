#!/bin/sh
# The book, in the container that holds its tools:  book/make.sh EDITION OUT [LANGUAGE...]      (ENGINE=podman for Podman)
# slides.LANGUAGE is the presentation in that language: slides/book.tex with the words of slides/LANGUAGE.tex.
# One language at a time: each needs up to 3.2 GB of memory. JOBS and MEMORY allow more where there is more.
# Traditional Chinese has no files of its own: it is made from zh-Hans, and zh-Hant.sed repairs what the converter gets wrong.
set -eu
here=$(cd "$(dirname "$0")" && pwd); e=${ENGINE:-docker}
tools=soul-book:$(cat "$here/Containerfile" "$here/warm.tex" | sha256sum | cut -c1-12)
[ "${1:-}" != --tools ] || { echo "$tools"; exit; }
edition=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); shift 2; [ $# -gt 0 ] || set -- en ja fr zh-Hans zh-Hant slides.en slides.ja slides.fr slides.zh-Hans slides.zh-Hant
"$e" image inspect "$tools" > /dev/null 2>&1 || "$e" build -q --network host -t "$tools" -f "$here/Containerfile" "$here" > /dev/null
[ "$e" = docker ] && u="--user $(id -u):$(id -g)" || u=
# shellcheck disable=SC2086
"$e" run --rm $u --memory "${MEMORY:-4g}" --network none -e JOBS="${JOBS:-1}" -v "$here/..":/repo:ro -v "$out":/out -w /repo/book "$tools" sh -euc '
  edition=$1; shift
  hant() { mkdir -p "${2%/*}"; opencc -c s2twp -i "$1" | sed -f zh-Hant.sed > "$2"; }
  one() {
    t=/out/tex.$1; mkdir -p "$t"; python3 facts.py "$t" "$edition"
    case $1 in
      zh-Hant) for f in zh-Hans/*.tex; do hant "$f" "$t/zh-Hant/${f##*/}"; done; from=$t/zh-Hant/book.tex;;
      slides.*) from="\\def\\soullang{${1#slides.}}\\input{slides/book.tex}"
        [ "$1" != slides.zh-Hant ] || hant slides/zh-Hans.tex "$t/slides/zh-Hant.tex";;
      *) from=$1/book.tex;;
    esac
    for i in 1 2 3; do TEXINPUTS=".:$t:" lualatex -interaction=nonstopmode -halt-on-error -output-directory="$t" -jobname="soul-desktop.$1" "$from" > "$t/run.txt" 2>&1 ||
      { echo "$1:"; grep -A8 "^!" "$t/run.txt"; return 1; }; done
    cp "$t/soul-desktop.$1.pdf" /out/; echo "$1: $(pdfinfo "/out/soul-desktop.$1.pdf" | grep Pages)"
  }
  red=0; running=
  for l; do
    set -- $running; [ $# -lt "$JOBS" ] || { wait "$1" || red=1; shift; running=$*; }
    one "$l" & running="$running $!"
  done
  for p in $running; do wait "$p" || red=1; done; exit $red' sh "$edition" "$@"
