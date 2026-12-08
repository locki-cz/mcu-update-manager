# Standalone Panel: v0.2.0 Beta.1

The root installer registers this independent application in Mainsail navigation
and nginx. A single `mcu-update-manager` Git updater covers backend, profiles and
the committed public files in `ui/`. The printer does not need Node.js or rebuild
Mainsail/Fluidd. Real-printer testing is still required for this beta.

## Local Preview

```bash
cd web
pnpm install --frozen-lockfile
pnpm run dev
```

Open `http://127.0.0.1:5190/?demo=1` for the **read-only illustrative demo**.
It does not connect to a printer or send firmware commands. No demo event is
written to real history.

```bash
pnpm test
pnpm run typecheck
pnpm run build
pnpm run publish:ui
```

Production files are generated in `dist/`; `publish:ui` also replaces the owned
public `../ui/` output, including third-party licenses. Commit this output with
source changes. CI checks that it matches a fresh build. The build copies the shared
firmware workflow into an ignored generated directory; edit the canonical
`frontend/McuUpdateManagerPanel.vue`, not that generated copy.

## Connection and Safety

The real application expects same-origin Moonraker HTTP/WebSocket routes and a
matching protocol-v2 backend with its supervised worker. It supports Moonraker
login and keeps its own credentials in session storage, separated by API prefix.
It does not read Mainsail/Fluidd tokens or put credentials in URLs.

Firmware commands retain the shared wizard, human hardware review, backend idle
checks and single-use confirmed flash plans. Unknown or stale printer state
blocks actions. History contains recorded operations and observed Aldis runs;
earlier updates and missing timestamps cannot be reconstructed automatically.
Rollback remains subject to available artifacts and normal compatibility checks.

The old embedded frontend/adapters remain available for development. The archived
Mainsail patch is in `frontend/legacy/`. The default installer does not inject a
panel into Machine. With `--replace-embedded`, a detected supported old patched
frontend is backed up and restored to its same official upstream version.
