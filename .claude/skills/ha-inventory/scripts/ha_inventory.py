# /// script
# requires-python = ">=3.11"
# dependencies = ["websockets>=13"]
# ///
"""Write a read-only Home Assistant inventory to docs/local/ha-inventory.md."""

import asyncio
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from websockets.asyncio.client import connect

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "docs/local/ha-inventory.md"
# The only commands this script sends; all of them just read.
COMMANDS = {
    "config": "get_config",
    "areas": "config/area_registry/list",
    "devices": "config/device_registry/list",
    "entities": "config/entity_registry/list",
    "entries": "config_entries/get",
    "states": "get_states",
}


def settings():
    values = {}
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.strip().startswith("#"):
                values[key.strip()] = value.strip().strip("\"'")
    url = os.environ.get("HA_URL") or values.get("HA_URL")
    token = os.environ.get("HA_TOKEN") or values.get("HA_TOKEN")
    if not url:
        sys.exit("HA_URL is empty. Set it in .env.")
    if not token:
        sys.exit("HA_TOKEN is empty. Set it in .env.")
    return url.rstrip("/"), token


async def fetch(url, token):
    ws_url = url.replace("http", "ws", 1) + "/api/websocket"
    async with connect(ws_url, max_size=None, open_timeout=10, proxy=None) as ws:
        await ws.recv()
        await ws.send(json.dumps({"type": "auth", "access_token": token}))
        if json.loads(await ws.recv())["type"] != "auth_ok":
            sys.exit("Token rejected. Not retrying.")
        data = {}
        for number, (name, command) in enumerate(COMMANDS.items(), 1):
            await ws.send(json.dumps({"id": number, "type": command}))
            reply = json.loads(await ws.recv())
            if not reply.get("success"):
                print(
                    f"warning: {command} failed: {reply.get('error', {}).get('message')}",
                    file=sys.stderr,
                )
            data[name] = reply.get("result") if reply.get("success") else None
        return data


def cell(value):
    return str(value or "-").replace("|", "/").replace("\n", " ")


def table(header, rows):
    if not rows:
        return ["None.", ""]
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return lines + ["| " + " | ".join(map(cell, row)) + " |" for row in rows] + [""]


def render(data):
    config = data["config"] or {}
    areas = {a["area_id"]: a["name"] for a in data["areas"] or []}
    devices = {d["id"]: d for d in data["devices"] or []}
    entries = data["entries"] or []
    entities = {e["entity_id"]: e for e in data["entities"] or []}
    states = data["states"] or []
    domains = {e["entry_id"]: e["domain"] for e in entries}

    def area_of(entity_id):
        entity = entities.get(entity_id, {})
        device = devices.get(entity.get("device_id"), {})
        return areas.get(entity.get("area_id") or device.get("area_id"), "-")

    def name_of(state):
        return state["attributes"].get("friendly_name") or state["entity_id"]

    failed = [name for name, value in data.items() if value is None]
    out = [
        "# Home Assistant inventory",
        "",
        f"Generated {datetime.now():%Y-%m-%d %H:%M}. Private: do not commit.",
        "",
        f"- Version: {config.get('version', 'unknown')}",
        f"- Areas: {len(areas)}, devices: {len(devices)}, entities with a state: {len(states)}",
    ]
    if failed:
        out.append(f"- **Incomplete:** could not read {', '.join(failed)}")

    out += ["", "## Integrations", ""]
    counts = Counter((e["domain"], e["state"]) for e in entries)
    out += table(
        ["Integration", "State", "Entries"], [(d, s, n) for (d, s), n in sorted(counts.items())]
    )

    out += ["## Devices by area", ""]
    grouped = defaultdict(list)
    for d in devices.values():
        if d.get("entry_type") == "service":
            continue
        source = sorted({domains[i] for i in d.get("config_entries", []) if i in domains})
        note = "disabled" if d.get("disabled_by") else ""
        grouped[areas.get(d.get("area_id"), "No area")].append(
            (
                d.get("name_by_user") or d.get("name"),
                d.get("manufacturer"),
                d.get("model"),
                ", ".join(source),
                note,
            )
        )
    for area in sorted(grouped, key=lambda a: (a == "No area", a)):
        out += [f"### {area}", ""]
        out += table(
            ["Device", "Maker", "Model", "Integration", "Note"],
            sorted(grouped[area], key=lambda r: str(r[0])),
        )

    out += ["## Automations", ""]
    out += table(
        ["Automation", "State", "Last run"],
        sorted(
            (name_of(s), s["state"], (s["attributes"].get("last_triggered") or "never")[:16])
            for s in states
            if s["entity_id"].startswith("automation.")
        ),
    )

    out += ["## Unavailable entities", ""]
    out += table(
        ["Entity", "Area"],
        sorted(
            (s["entity_id"], area_of(s["entity_id"])) for s in states if s["state"] == "unavailable"
        ),
    )

    out += ["## Batteries at 20% or below", ""]
    low = []
    for s in states:
        if s["attributes"].get("device_class") == "battery":
            try:
                level = float(s["state"])
            except ValueError:
                if s["entity_id"].startswith("binary_sensor.") and s["state"] == "on":
                    low.append((name_of(s), "low"))
                continue
            if level <= 20:
                low.append((name_of(s), f"{level:.0f}%"))
    out += table(["Device", "Level"], sorted(low))

    out += ["## Entities by type", ""]
    out += table(
        ["Type", "Count"], Counter(s["entity_id"].split(".")[0] for s in states).most_common()
    )
    return "\n".join(out)


def main():
    url, token = settings()
    try:
        data = asyncio.run(fetch(url, token))
    except (OSError, TimeoutError) as error:
        sys.exit(f"Cannot connect to {url}: {error}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(data))
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
