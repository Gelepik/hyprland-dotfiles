#!/usr/bin/env python3
"""Read GPU load for Waybar without polling a suspended dedicated GPU."""
from html import escape
import json
from pathlib import Path
import subprocess


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def percentage(value):
    try:
        percent = int(value)
    except ValueError:
        return None
    return percent if 0 <= percent <= 100 else None


def nvidia_load(device):
    try:
        output = subprocess.check_output(
            [
                "nvidia-smi", "-i", device.name, "--query-gpu=name,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            text=True, stderr=subprocess.DEVNULL, timeout=2,
        ).strip()
        name, load = output.rsplit(",", 1)
        return name, percentage(load)
    except (OSError, ValueError, subprocess.SubprocessError):
        return "NVIDIA", None


def status(devices=Path("/sys/bus/pci/devices")):
    loads = []
    tooltip = []
    for device in sorted(devices.glob("*")):
        if not read(device / "class").startswith("0x03"):
            continue
        vendor = read(device / "vendor")
        if vendor not in {"0x1002", "0x10de"}:
            continue
        name = "AMD Radeon" if vendor == "0x1002" else "NVIDIA"
        power = read(device / "power/runtime_status")
        if power in {"suspended", "suspending"}:
            tooltip.append(f"{name}: спит")
            continue
        if vendor == "0x1002":
            load = percentage(read(device / "gpu_busy_percent"))
        else:
            name, load = nvidia_load(device)
        if load is None:
            tooltip.append(f"{escape(name)}: загрузка недоступна")
        else:
            tooltip.append(f"{escape(name)}: {load}%")
            loads.append(load)
    return {
        "text": f"{max(loads)}%" if loads else "—",
        "tooltip": "\n".join(tooltip) or "AMD/NVIDIA GPU не найдены",
    }


if __name__ == "__main__":
    print(json.dumps(status(), ensure_ascii=False))
