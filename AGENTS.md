# Home Assistant repository

Blueprints, agent guidance and a web app for a home running Home Assistant OS.
The app is Django with Vue pages through Inertia. Commands are in `README.md`.

## Privacy

This repository is **public**. Never put these in a tracked file or commit message:
tokens, passwords, IP or MAC addresses, Wi-Fi names, location, or names of people and their devices.
They belong in `docs/local/` or `.env`, which Git ignores.

## Where things are

- `blueprints/automation/`: automation blueprints
- `scenes/`: light scenes per room, in Hue button order, with placeholder light names
- `scripts/apply_scenes.py`: sends the dimmer blueprint and a room's scenes to Home Assistant; previews unless given `--apply`
- `scripts/rename_lights.py`: names WiZ devices `<room>_<location>_<code>` from `docs/local/lights.yaml`; previews
  unless given `--apply`. Afterwards update `docs/local/rooms.yaml` and re-apply the room's scenes.
- `scripts/copy_backups.py`: copies the newest 3 Home Assistant backups to a Windows folder; run daily by a
  Windows scheduled task through `copy_backups_daily.sh`
- `docs/local/rooms.yaml`: matches scene light names to real lights and automations (private)
- `config/`: Django settings and URLs
- `core/`: the Django app
- `frontend/src/pages/`: Vue pages, named as in `@inertia("Home")`
- `docs/local/network.md`: network layout and device list (private, may be missing in a fresh clone)
- `docs/local/ha-inventory.md`: generated Home Assistant inventory (private)
- `.claude/skills/ha-inventory/`: skill that refreshes the inventory, read-only
- `.env`: Home Assistant and Django settings; see `.env.example`. Do not print its contents.

## Working rules

- Read `docs/local/` before answering questions about the home. Refresh the inventory if it looks stale.
- Home Assistant is served on port 80 here, not the default 8123.
- Reading state is fine. Ask before anything that changes the home: calling actions, editing
  automations, restarting Home Assistant, or changing router settings.
- Use current blueprint syntax: `triggers`, `conditions`, `actions`, and `action:` instead of `service:`.
- Changing a blueprint's inputs can break automations that already use it. Check before renaming any.

## Web app rules

- Vite only builds files; Django serves them. Do not add a Vite dev server.
- Use `uv` for Python packages and `npm` for frontend packages.
- Inertia props are visible in the browser. Never put `HA_TOKEN` or other secrets in them.
- Call Home Assistant from Django, not from Vue.
- After a change, run the checks in `README.md`, and `npm run build` if the frontend changed.

## Commits and releases

- Write commit messages as Conventional Commits (`feat: ...`, `fix: ...`, `docs: ...`). They set the version.
- Do not edit the version or `CHANGELOG.md` by hand. semantic-release updates them.
- Do not run `semantic-release version` without `--noop` unless asked. It pushes and publishes a release.
