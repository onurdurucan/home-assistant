---
name: ha-inventory
description: Refresh and read the private inventory of this home's Home Assistant setup (integrations, areas, devices, automations, unavailable entities, low batteries). Use when asked what is connected, what is broken or offline, or before designing automations.
---

# Home Assistant inventory

1. Run from the repository root:

   ```bash
   uv run .claude/skills/ha-inventory/scripts/ha_inventory.py
   ```

2. Read `docs/local/ha-inventory.md` and answer from it.

The script only reads. It writes that one file, which Git ignores. Do not copy its contents into
tracked files, because the repository is public.

If it fails:

- **HA_TOKEN is empty:** ask the user to create a long-lived access token in their Home Assistant
  profile, under Security, and put it in `.env` themselves. Do not ask for it in chat.
- **Token rejected:** stop, do not retry. Repeated failures can get this computer's address banned.
- **Cannot connect:** this computer must be on the same network as Home Assistant. Check `HA_URL`.
