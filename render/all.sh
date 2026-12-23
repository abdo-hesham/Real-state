#!/bin/sh
# all.sh <render dir>  every final image, one GPU job at a time (several hours on a laptop RTX 4000). Then: sh assets.sh <render dir>
# Safe to run again after an interruption: finished images are kept and skipped. Delete a file to render it again.
R="$1"; for d in still mask fl vs vp; do mkdir -p "$R/$d"; done
r() {  # script mode names folder suffix width samples
  todo=""; for n in $(echo "$3" | tr , ' '); do [ -s "$R/$4/$n$5" ] || todo="$todo,$n"; done; todo="${todo#,}"
  [ -z "$todo" ] || sh r.sh "$1" "$2" "$todo" "$R/$4" "$6" "$7"
}
r masterplan.py still m1,m2,m3,m4 still .jpg 2560 56
r masterplan.py mask m1,m2,m3,m4,v1,v2,v3 mask .png 2560 1
r villa.py still living,terrace vs .jpg 2560 96
r villa.py still bedroom,kitchen,stair,pool vs .jpg 2560 96
r masterplan.py still v1,v2,v3 still .jpg 2560 56
r masterplan.py still a1,a2,a3 still .jpg 1920 48
r villa.py pano entry,living,terrace,kitchen,bedroom vp .jpg 4096 56
for p in club-deck,club-bar suites-room,suites-terrace arrival-lobby,arrival-court hotel-lobby,hotel-pool; do r places.py pano $p vp .jpg 4096 56; done
for f in m1-m2 m2-m3 m3-m4 m4-m1 v1-v2 v2-v3 v3-v1; do r masterplan.py flight $f fl _0022.jpg 1280 12; done
