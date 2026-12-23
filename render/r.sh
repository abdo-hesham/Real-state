#!/bin/sh
# r.sh <script.py> <args...>  quiet headless Blender run
S="$1"; shift
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P "$S" -- "$@" 2>&1 | grep -E "Error|error:|File \"C|DONE|Time:|Traceback|line [0-9]+|out of memory" | grep -v "HIP" | tail -${TAIL:-15}
