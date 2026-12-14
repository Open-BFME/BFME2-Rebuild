#!/usr/bin/env bash
# One game run of a linked image, on the private nightly image.
#   play.sh JOB_DIR IMAGE_EXE NIGHTLY_ROOT TOOL.py ARGS...
# NIGHTLY_ROOT holds game/ (installed game), prefix64/ (Wine prefix), py64/ (Windows Python), appdata/ and
# harness/ (the game test tools). Each run gets private copies of the prefix and the small game files; the large
# archives are linked read-only. Results land in JOB_DIR/out; JOB_DIR/out/done.json records the exit code.
set -u
J=$1 IMG=$2 R=$3; shift 3; TOOL=$1; shift
IMGDIR=$(dirname "$IMG")
for need in "$R/game" "$R/prefix64" "$R/py64" "$R/appdata" "$R/harness/tools/$TOOL" "$IMG"; do
  if [ ! -e "$need" ]; then echo "play.sh: expected $need; found nothing" >&2; exit 90; fi
done
for f in exit.map image_receipt.json; do   # the test tool refuses a real image without both beside it
  [ -e "$IMGDIR/$f" ] || { echo "play.sh: expected $IMGDIR/$f; found nothing" >&2; exit 92; }
done
for cmd in wine wineserver Xvfb xauth mcookie; do
  command -v "$cmd" >/dev/null || { echo "play.sh: expected the command $cmd on the image; found none" >&2; exit 91; }
done
# Every check above runs before anything is allocated; from here on the trap releases whatever exists.
W= X= XP=
cleanup() {
  if [ -n "$XP" ]; then wineserver -k 2>/dev/null; kill "$XP" 2>/dev/null; wait "$XP" 2>/dev/null; fi
  [ -z "$X" ] || rm -rf "$X"
  [ -z "$W" ] || rm -rf "$W"
}
trap cleanup EXIT
trap 'exit 99' INT TERM HUP
fail() { echo "play.sh: expected $*; found it failed" >&2; exit 93; }
W=$(mktemp -d "${RUNNER_TEMP:-/tmp}/bfme-play.XXXXXX") || fail "a temporary directory"
S=$W/slot
mkdir -p "$S/game" "$J/out" "$J/image" || fail "the job directories"
for f in exit.exe exit.map image_receipt.json; do
  cp "$IMGDIR/$f" "$J/image/$f" || fail "to copy $IMGDIR/$f into the job"
done
mkdir -p "$J/harness" && cp -a "$R/harness/." "$J/harness/" && mkdir -p "$J/harness/build" || fail "the harness copied"
cp "$(dirname "$0")/regset.py" "$J/regset.py" || fail "regset.py copied"
for d in prefix64 appdata py64; do mkdir -p "$S/$d" && cp -a "$R/$d/." "$S/$d/" || fail "$d copied"; done
# Every directory and file is staged one by one, so any single failure stops the run (find -exec would hide it).
( cd "$R/game" && find . -type d -print0 ) > "$W/dirs" || fail "the game's directories listed"
( cd "$R/game" && find . -type f -print0 ) > "$W/files" || fail "the game's files listed"
while IFS= read -r -d '' f; do
  mkdir -p "$S/game/$f" || fail "the game directory $f created"
done < "$W/dirs"
while IFS= read -r -d '' f; do
  size=$(stat -c %s "$R/game/$f") || fail "the size of the game file $f read"
  if [ "$size" -gt 20971520 ]; then
    ln -s "$R/game/$f" "$S/game/$f" || fail "the game file $f linked"
  else
    cp -p "$R/game/$f" "$S/game/$f" || fail "the game file $f copied"
  fi
done < "$W/files"
cp "$J/image/exit.exe" "$S/game/game.dat" || fail "the image installed as game.dat"
DD=$S/prefix64/dosdevices
for p in "$DD"/?:; do n=$(basename "$p"); [ "$n" = c: ] || rm -f "$p"; done
{ ln -s "$S/game" "$DD/g:" && ln -s "$S/py64" "$DD/p:" && ln -s "$S/appdata" "$DD/s:" && ln -s "$J/harness" "$DD/h:" && ln -s "$J" "$DD/i:"; } || fail "the drive links"
D=:91
X=$(mktemp -d) || fail "a temporary directory for the display"; export XAUTHORITY=$X/auth
xauth -q -f "$XAUTHORITY" add "$D" . "$(mcookie)" || fail "the display cookie written"
export WINEPREFIX=$S/prefix64 WINEARCH=win64 WINEDEBUG=-all DISPLAY=$D BFME_PRIVATE_DISPLAY=$D \
       LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe PYTHONUTF8=1 PYTHONUNBUFFERED=1
if [ -e "/tmp/.X11-unix/X${D#:}" ]; then echo "play.sh: expected display $D free; found it in use" >&2; exit 97; fi
Xvfb "$D" -auth "$XAUTHORITY" -nolisten tcp -screen 0 2048x1536x24 +extension GLX >/dev/null 2>&1 & XP=$!
for _ in $(seq 50); do [ -e "/tmp/.X11-unix/X${D#:}" ] && break; sleep 0.2; done
T0=$(date -u +%s)
cd "$J/harness" || exit 98
wine 'P:\python.exe' 'I:\regset.py' 2>&1 | tr -d '\r' | tail -1
wineserver -w
timeout --kill-after=60 6600 nice -n 10 wine 'P:\python.exe' "H:\\tools\\$TOOL" "$@" --game-dir 'G:\' --appdata 'S:\' \
  --real-image 'I:\image\exit.exe' > "$J/out/tool.log" 2>&1
RC=$?
wineserver -k 2>/dev/null
if [ -d "$J/harness/build" ]; then
  find "$J/harness/build" -newermt "@$T0" -type f \( -name '*.json' -o -name '*.txt' -o -name '*.log' \) -print0 > "$W/out_files" || fail "output files listed"
  while IFS= read -r -d '' f; do
    cp "$f" "$J/out/" || fail "output $(basename "$f") copied"
  done < "$W/out_files"
fi
printf '{"rc":%s,"seconds":%s}\n' "$RC" "$(( $(date -u +%s) - T0 ))" > "$J/out/done.json" || fail "exit record written"
echo "play.sh: $TOOL exit $RC"
exit 0
