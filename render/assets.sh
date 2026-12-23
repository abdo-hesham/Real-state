#!/bin/sh
# assets.sh <render dir>  turns finished renders into web files. Run from render/.
# Expects still/ mask/ fl/ vs/ vp/ inside <render dir>; anything missing is skipped.
R="$1"; A=../assets; ff() { ffmpeg -v error -y "$@"; }
grade() { case $1 in m*) echo "curves=all='0/0 0.25/0.21 0.7/0.76 1/1',colorbalance=rm=0.03:bm=-0.02:rh=0.03:bh=-0.03,vibrance=intensity=0.18";; *) echo "curves=all='0/0 0.25/0.22 0.7/0.75 1/1',colorbalance=rm=0.02:bm=-0.01:rh=0.02:bh=-0.02,vibrance=intensity=0.10";; esac; }   # same grade on stills and flights
for f in "$R"/still/[mv]?.jpg; do [ -f "$f" ] || continue; n=$(basename "$f" .jpg); G=$(grade $n); ff -i "$f" -vf "$G" -q:v 4 $A/views/$n.jpg & ff -i "$f" -vf "$G,scale=1600:-1:flags=lanczos" -q:v 4 $A/views/$n-md.jpg & ff -i "$f" -vf "$G,scale=800:-1:flags=lanczos" -q:v 4 $A/views/$n-sm.jpg & wait; done
for f in "$R"/still/a?.jpg; do [ -f "$f" ] && ff -i "$f" -vf "$(grade a),scale=1000:-1:flags=lanczos" -q:v 4 "$A/stills/$(basename "$f")"; done
for f in "$R"/vs/*.jpg; do [ -f "$f" ] && { n=$(basename "$f" .jpg); ff -i "$f" -q:v 4 $A/stills/$n.jpg; ff -i "$f" -vf scale=320:-1:flags=lanczos -q:v 4 $A/stills/$n-sm.jpg; }; done
for f in "$R"/vp/*.jpg; do [ -f "$f" ] || continue; n=$(basename "$f" .jpg); ff -i "$f" -q:v 4 $A/panos/$n.jpg; ff -i "$f" -vf scale=2048:-1:flags=lanczos -q:v 4 $A/panos/$n-sm.jpg; ff -i "$f" -vf "crop=iw*.34:iw*.19:iw*.33:ih*.33,scale=300:-1" -q:v 4 $A/panos/$n-thumb.jpg; done
for p in m1-m2 m2-m3 m3-m4 m4-m1 v1-v2 v2-v3 v3-v1; do
  [ -f "$R/fl/${p}_0022.jpg" ] || continue; a=${p%-*}; b=${p#*-}; G=$(grade $a); E="-c:v libx264 -crf 23 -preset slow -pix_fmt yuv420p -movflags +faststart -an"
  ff -framerate 24 -i "$R/fl/${p}_%04d.jpg" -vf "$G" $E $A/flights/$a-$b.mp4 & ff -framerate 24 -i "$R/fl/${p}_%04d.jpg" -vf "$G,reverse" $E $A/flights/$b-$a.mp4 & wait
done
[ -n "$(ls "$R"/mask/*.png 2>/dev/null)" ] && uv run --no-project --with opencv-python-headless python masks.py "$R/mask" ../data/masks.json
du -sh $A/*
