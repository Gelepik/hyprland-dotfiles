#!/usr/bin/env python3
"""Output device picker opened from the Waybar volume button."""
import json
import shutil
import subprocess
import sys


def output(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.PIPE).strip()


def menu(title, rows):
    result = subprocess.run(
        [
            "wofi", "--dmenu", "--insensitive", "--no-custom-entry",
            "--location", "left",
            "--prompt", title, "--cache-file", "/dev/null",
        ],
        input="\n".join(rows) + "\n", text=True, stdout=subprocess.PIPE,
        check=False,
    )
    return result.stdout.rstrip("\n") if result.returncode == 0 else ""


def friendly_name(sink, port, fallback):
    name = sink["name"]
    props = sink.get("properties") or {}
    identity = " ".join(
        str(value or "") for value in (
            name, sink.get("description"), props.get("device.description"),
            props.get("device.product.name"), props.get("node.nick"),
            props.get("bluez5.alias"),
        )
    ).lower()
    if "airpods" in identity and "pro" in identity:
        return "AirPods Pro 3"
    if "g435" in identity or ("logitech" in identity and "headset" in identity):
        return "Наушники Логитеч"
    if "speaker" in (port or {}).get("name", "").lower():
        return "Динамики"
    if not port and name.startswith("alsa_output.pci-") and ".analog-" in name:
        return "Динамики"
    return fallback


def show_outputs():
    sinks = json.loads(output("pactl", "--format=json", "list", "sinks"))
    if not sinks:
        menu("Вывод звука", ["Нет доступных устройств"])
        return

    default = output("pactl", "get-default-sink")
    choices = {}
    for sink in sinks:
        name = sink["name"]
        ports = [
            port for port in sink.get("ports", [])
            if str(port.get("availability", "")).lower().replace("_", " ")
            not in {"no", "not available", "unavailable"}
        ]
        for port in ports or [None]:
            port_name = port["name"] if port else None
            active = name == default and (not port or sink.get("active_port") == port_name)
            description = " ".join((sink.get("description") or name).split())
            if port:
                description += " · " + " ".join(port["description"].split())
            description = friendly_name(sink, port, description)
            label = f"{'●' if active else '○'}  {description}"
            if label in choices:
                label += f"  [{sink['index']}]"
            choices[label] = name, port_name

    selection = choices.get(menu("Вывод звука", choices))
    if selection is None:
        return

    name, port = selection
    if port:
        output("pactl", "set-sink-port", name, port)
    previous = output("pactl", "get-default-sink")
    if name == previous:
        return
    old_index = next((sink["index"] for sink in sinks if sink["name"] == previous), None)
    output("pactl", "set-default-sink", name)
    streams = json.loads(output("pactl", "--format=json", "list", "sink-inputs"))
    for stream in streams:
        if stream["sink"] == old_index:
            subprocess.run(
                ["pactl", "move-sink-input", str(stream["index"]), name],
                stdout=subprocess.DEVNULL, check=False,
            )


if __name__ == "__main__":
    try:
        show_outputs()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        if shutil.which("notify-send"):
            subprocess.run(
                ["notify-send", "Waybar", "Не удалось открыть список или применить выбор."],
                check=False,
            )
        sys.exit(1)
