# /// script
# requires-python = ">=3.12"
# dependencies = ["python-dotenv>=1", "pyyaml>=6", "websockets>=13"]
# ///
"""Send the dimmer blueprint and one room's scenes from this repo to Home Assistant.

Previews by default. Add --apply to make the changes. Scenes are saved, never turned on.
Scenes this script made earlier that are no longer in the room's file are deleted,
unless another automation, script or scene uses them.
"""

import argparse
import asyncio
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

import yaml
from dotenv import load_dotenv
from websockets.asyncio.client import connect

ROOT = Path(__file__).resolve().parent.parent
BLUEPRINT = ROOT / "blueprints/automation/hue_dimmer_switch_control.yaml"


def rest(path, body=None, method=None):
    request = urllib.request.Request(
        os.environ["HA_URL"].rstrip("/") + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['HA_TOKEN']}",
            "Content-Type": "application/json",
        },
        method=method,
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


async def websocket(*commands):
    url = os.environ["HA_URL"].rstrip("/").replace("http", "ws", 1) + "/api/websocket"
    async with connect(url, max_size=None, open_timeout=10, proxy=None) as ws:
        await ws.recv()
        await ws.send(json.dumps({"type": "auth", "access_token": os.environ["HA_TOKEN"]}))
        if json.loads(await ws.recv())["type"] != "auth_ok":
            sys.exit("Token rejected. Not retrying.")
        results = []
        for number, command in enumerate(commands, 1):
            await ws.send(json.dumps({"id": number, **command}))
            reply = json.loads(await ws.recv())
            if not reply["success"]:
                sys.exit(f"{command['type']} failed: {reply['error']['message']}")
            results.append(reply["result"])
        return results


def as_list(value):
    return [value] if isinstance(value, str) else value


def scene_body(scene, lights):
    entities = {
        entity_id: {"state": "on", **light}
        for name, light in scene["lights"].items()
        for entity_id in as_list(lights[name])
    }
    return {
        "id": scene["id"],
        "name": scene["name"],
        "icon": scene["icon"],
        "entities": entities,
        "metadata": {entity_id: {"entity_only": True} for entity_id in entities},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("room", help="name of a file in scenes/, such as bedroom")
    parser.add_argument("--apply", action="store_true", help="make the changes")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    room = yaml.safe_load((ROOT / "docs/local/rooms.yaml").read_text())[args.room]
    scenes = yaml.safe_load((ROOT / f"scenes/{args.room}.yaml").read_text())["scenes"]
    # Not in the Hue button's list. The Power button uses it to record that the room is off.
    off = {
        "id": f"{args.room}_off",
        "name": f"{args.room.replace('_', ' ').title()} Off",
        "icon": "mdi:lightbulb-off",
        "lights": {name: {"state": "off"} for name in room["lights"]},
    }
    bodies = [scene_body(scene, room["lights"]) for scene in [*scenes, off]]
    room_lights = list(bodies[-1]["entities"])

    states = {state["entity_id"]: state for state in rest("/api/states")}
    for body in bodies:
        for entity_id, light in body["entities"].items():
            if entity_id not in states:
                sys.exit(f"{entity_id} does not exist in Home Assistant.")
            effects = states[entity_id]["attributes"].get("effect_list") or []
            if "effect" in light and light["effect"] not in effects:
                sys.exit(f"{entity_id} has no effect called {light['effect']}.")

    # Scenes made in the Home Assistant app have numeric ids, so they never match the room name.
    keep = {body["id"] for body in bodies}
    old = {
        state["attributes"]["id"]: entity_id
        for entity_id, state in states.items()
        if entity_id.startswith("scene.")
        and str(state["attributes"].get("id", "")).startswith(f"{args.room}_")
        and state["attributes"]["id"] not in keep
    }

    searches = [
        {"type": "search/related", "item_type": "entity", "item_id": entity_id}
        for entity_id in old.values()
    ]
    in_use = {}
    for (scene_id, entity_id), related in zip(
        list(old.items()), asyncio.run(websocket(*searches)), strict=True
    ):
        users = [
            user
            for kind in ("automation", "script", "scene")
            for user in related.get(kind, [])
            if user not in states or states[user]["attributes"].get("id") != room["automation"]
        ]
        if users:
            in_use[entity_id] = users
            del old[scene_id]

    automation_path = f"/api/config/automation/config/{room['automation']}"
    automation = rest(automation_path)
    blueprint_path = automation["use_blueprint"]["path"]
    print(f"Automation: {automation['alias']}")
    print(f"Blueprint:  {blueprint_path}")
    print(f"Scenes now: {automation['use_blueprint']['input'].get('scenes', [])}")
    print("Scenes to set, in order:")
    for body in bodies[:-1]:
        print(f"  {body['name']}")
    print(f"Old scenes to delete: {', '.join(old.values()) or 'none'}")
    for entity_id, users in in_use.items():
        print(f"Old scene kept: {entity_id}, used by {', '.join(users)}")
    print(f"Lights that catch up when they reconnect: {len(room_lights)}")
    if not args.apply:
        print("Preview only. Add --apply to make these changes.")
        return

    for body in bodies:
        rest(f"/api/config/scene/config/{body['id']}", body)
    # Home Assistant takes a moment to register new scenes.
    for _ in range(20):
        registry = asyncio.run(websocket({"type": "config/entity_registry/list"}))[0]
        found = {
            e["unique_id"]: e["entity_id"] for e in registry if e["entity_id"].startswith("scene.")
        }
        missing = [body["id"] for body in bodies if body["id"] not in found]
        if not missing:
            break
        time.sleep(0.5)
    else:
        sys.exit(f"Scenes saved but not registered: {', '.join(missing)}. Run this again.")
    scene_ids = [found[body["id"]] for body in bodies]

    installed = asyncio.run(websocket({"type": "blueprint/list", "domain": "automation"}))[0]
    save = {
        "type": "blueprint/save",
        "domain": "automation",
        "path": blueprint_path,
        "yaml": BLUEPRINT.read_text(),
        "allow_override": True,
    }
    source_url = installed[blueprint_path]["metadata"].get("source_url")
    if source_url:
        save["source_url"] = source_url
    set_area = [
        {"type": "config/entity_registry/update", "entity_id": i, "area_id": room["area"]}
        for i in scene_ids
    ]
    asyncio.run(websocket(save, *set_area))

    automation["use_blueprint"]["input"].update(
        scenes=scene_ids[:-1], off_scene=scene_ids[-1:], synced_lights=room_lights
    )
    rest(automation_path, automation)
    # Last, so the button never points at a deleted scene.
    for scene_id in old:
        rest(f"/api/config/scene/config/{scene_id}", method="DELETE")
    print(f"Applied: {', '.join(scene_ids)}")


if __name__ == "__main__":
    main()
