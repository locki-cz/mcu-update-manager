# Archived Embedded UI

The root `McuUpdateManagerPanel.vue`, Fluidd adapter and helper files are retained
for the explicit `prepare_frontend.py --legacy-embedded` migration path and its
ownership/restore tests. They are not imported or copied by the standalone build.

Active UI lives in `web/src/views/`; firmware state and API orchestration live in
`web/src/services/`. New changes belong there, not in this archived presentation.
