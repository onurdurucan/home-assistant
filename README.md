# home-assistant

Home Assistant blueprints, plus a Django, Vue and Inertia web app.

## Light scenes

The Hue button on a dimmer cycles through the scenes in `scenes/<room>.yaml`, in file order.
Each room has five scenes, and each scene has two versions: main light on, then main light off.
Applying also deletes the room's older scenes that are no longer in the file,
unless something else in Home Assistant, such as another automation, uses them.

```bash
uv run scripts/apply_scenes.py bedroom            # preview
uv run scripts/apply_scenes.py bedroom --apply    # save to Home Assistant
```

This needs `docs/local/rooms.yaml`, which is not in Git:

```yaml
bedroom:
  area: bedroom
  automation: "<id of the dimmer automation>"
  lights:
    light_1: light.example_one
    light_2: light.example_two
    spots_a: [light.example_three, light.example_four]    # a name can stand for several lights
```

The script also adds an "Off" scene per room. With it, a light that was still connecting to Wi-Fi
when a button was pressed follows that press once it is back.

## Backup copies

`scripts/copy_backups.py` copies Home Assistant's newest 3 automatic backups to `HA_BACKUP_DIR` in
`.env` and deletes its older copies. It runs in WSL and writes through Windows.

```bash
uv run scripts/copy_backups.py
```

`scripts/copy_backups_daily.sh` is for a daily Windows scheduled task. It retries and logs to
`docs/local/copy-backups.log`.

## Set up

Needs [uv](https://docs.astral.sh/uv/) and Node 22.12 or newer.

```bash
cp .env.example .env    # then fill in the values
uv sync
npm install
npm run build
uv run manage.py migrate
```

## Develop

```bash
npm run watch                 # terminal 1: rebuilds the Vue files when they change
uv run manage.py runserver    # terminal 2: http://localhost:8000
```

Django is the only server. Vite just builds files into `frontend/dist`, so refresh the browser to
see a change.

## Run in production

Set `DJANGO_DEBUG=0` and `DJANGO_ALLOWED_HOSTS` in `.env`, then:

```bash
npm ci && npm run build
uv sync --no-dev
uv run --no-dev manage.py migrate
uv run --no-dev manage.py collectstatic --noinput
uv run --no-dev gunicorn config.wsgi --bind 127.0.0.1:8000
```

Pages have no login yet. Add one before making the app reachable from other devices.

## Check

```bash
uv run manage.py test
uv run ruff check . && uv run ruff format --check .
```

## Release

[python-semantic-release](https://python-semantic-release.readthedocs.io/) works out the version from
commit messages, then updates `pyproject.toml`, `uv.lock` and `CHANGELOG.md`.

| Commit message | Release while on 0.x |
|---|---|
| `fix: ...` or `perf: ...` | patch, 0.1.0 to 0.1.1 |
| `feat: ...` | minor, 0.1.0 to 0.2.0 |
| `feat!: ...` (breaking change) | minor, 0.1.0 to 0.2.0 |
| `docs:`, `chore:`, `refactor:`, `test:`, `ci:`, `build:`, `style:` | none |

On an up-to-date `main` with nothing uncommitted:

```bash
uv run semantic-release --noop version                       # preview, changes nothing
GH_TOKEN=$(gh auth token) uv run semantic-release version    # commit, tag, push, GitHub release
```
