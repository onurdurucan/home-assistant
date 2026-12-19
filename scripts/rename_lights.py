# /// script
# requires-python = ">=3.12"
# dependencies = ["python-dotenv>=1", "pyyaml>=6", "websockets>=13"]
# ///
"""Name WiZ lights and sockets <room>_<location>_<code>, with their related entities.

Locations come from docs/local/lights.yaml. Previews by default; add --apply to rename.
"""

import argparse
import asyncio
import json
import re
from collections import Counter
from datetime import datetime

import yaml
from apply_scenes import ROOT, websocket
from dotenv import load_dotenv


def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="make the changes")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    raw = yaml.safe_load((ROOT / "docs/local/lights.yaml").read_text())
    locations = {str(code): place for code, place in raw.items()}
    devices, entities, areas = asyncio.run(
        websocket(
            {"type": "config/device_registry/list"},
            {"type": "config/entity_registry/list"},
            {"type": "config/area_registry/list"},
        )
    )
    rooms = {area["area_id"]: area["name"] for area in areas}
    taken = {entity["entity_id"] for entity in entities}
    wiz = [entity for entity in entities if entity["platform"] == "wiz"]

    device_rooms = {device["id"]: device["area_id"] for device in devices}
    mains = [e for e in wiz if e["entity_id"].startswith(("light.", "switch."))]
    shared = Counter(
        (device_rooms[e["device_id"]], locations.get(e["unique_id"][-6:].lower())) for e in mains
    )

    commands, renamed = [], {}
    for device in devices:
        mine = [e for e in wiz if e["device_id"] == device["id"]]
        main_entity = next(
            (e for e in mine if e["entity_id"].startswith(("light.", "switch."))), None
        )
        if not main_entity:
            continue
        code = main_entity["unique_id"][-6:].lower()
        room = rooms.get(device["area_id"])
        if not room:
            print(f"Skipped {main_entity['entity_id']}: it has no room")
            continue
        kind = "light" if main_entity["entity_id"].startswith("light.") else "socket"
        place = locations.get(code)
        # The code tells apart lights that have no location or share one.
        name = f"{room} {place or kind.title()}"
        if not place or shared[device["area_id"], place] > 1:
            name += f" {code.upper()}"
        base = f"{slug(room)}_{slug(place or kind)}_{code}"
        if device["name_by_user"] != name:
            commands.append(
                {
                    "type": "config/device_registry/update",
                    "device_id": device["id"],
                    "name_by_user": name,
                }
            )
        print(f"{name}")
        for entity in mine:
            old = entity["entity_id"]
            domain, object_id = old.split(".")
            if code not in object_id:
                print(f"  kept {old}: its code is not in the ID")
                continue
            new = f"{domain}.{base}{object_id.split(code, 1)[1]}"
            if new == old:
                continue
            if new in taken:
                raise SystemExit(f"{new} is already in use. Nothing was changed.")
            taken.add(new)
            renamed[old] = new
            commands.append(
                {"type": "config/entity_registry/update", "entity_id": old, "new_entity_id": new}
            )
            if entity is main_entity:
                print(f"  {old} -> {new}")

    print(f"{len(renamed)} entity IDs to change")
    if not args.apply:
        print("Preview only. Add --apply to make these changes.")
        return
    if commands:
        log = ROOT / f"docs/local/renamed-{datetime.now():%Y-%m-%d-%H%M%S}.json"
        log.write_text(json.dumps(renamed, indent=2))
        asyncio.run(websocket(*commands))
        print(f"Applied. Old and new IDs are in {log.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
