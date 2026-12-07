# Standalone Panel: v0.2.0 Beta

Development preview, not a released printer installation. The existing root
installer still installs the legacy embedded v0.1.3 panel. Standalone migration,
nginx/navigation integration and Moonraker web-asset updates are not implemented yet.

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
pnpm run build
```

The production files are generated in `dist/`. The build copies the shared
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

The old embedded frontend and both adapters remain in the repository. This
preview does not remove any installed panel or overwrite Mainsail/Fluidd.
