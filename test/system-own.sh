#!/bin/bash
# In a container of system-own.Containerfile, as root: Soul's core by build.sh as it is, then system-part.sh.
#   docker run --rm --init -v .:/soul:ro IMAGE bash /soul/test/system-own.sh
set -eu
home=/home/tester; echo "== $(uname -m)"
mkdir -p $home/run $home/shots; chmod 700 $home/run; : > $home/run/lacks; cp -R /soul $home/tree; chown -R tester $home
as_tester() { su tester -s /bin/bash -c "cd ~ && export LANG=C.UTF-8 SOUL_BUILD=$home/build SOUL_PATIENCE=${SOUL_PATIENCE:-100} && $1"; }
if as_tester "SOUL_ROOT=/ bash $home/tree/build.sh $home/build"; then echo "PASS the core builds"; else echo "FAIL the core builds"; exit 1; fi
as_tester "XDG_RUNTIME_DIR=$home/run SOUL_TREE=$home/tree SOUL_OUT=$home/shots bash $home/tree/test/system-part.sh"
