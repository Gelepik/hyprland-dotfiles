#!/usr/bin/env python3
"""Громкость играющего потока (а не всей системы).
   stream-volume.py get  <player>
   stream-volume.py up   <player>
   stream-volume.py down <player>"""
import json, subprocess, sys

STEP = 5
action = sys.argv[1] if len(sys.argv) > 1 else "get"
player = (sys.argv[2] if len(sys.argv) > 2 else "").split(".")[0].lower()


def sink_inputs():
    out = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"],
                         capture_output=True, text=True).stdout
    try:
        return json.loads(out)
    except Exception:
        return []


def pick(inputs):
    active = [i for i in inputs if not i.get("corked")]
    if player:
        props = lambda i: " ".join(str(v) for v in i.get("properties", {}).values()).lower()
        mine = [i for i in active if player in props(i)]
        if mine:
            return mine
    return active


def percent(i):
    vols = list(i.get("volume", {}).values())
    return int(vols[0]["value_percent"].rstrip("%")) if vols else 0


streams = pick(sink_inputs())
if not streams:
    sys.exit(0)

if action == "get":
    print(percent(streams[0]))
else:
    d = STEP if action == "up" else -STEP
    for s in streams:
        new = max(0, min(100, percent(s) + d))
        subprocess.run(["pactl", "set-sink-input-volume", str(s["index"]), f"{new}%"])
    print(max(0, min(100, percent(streams[0]) + d)))
