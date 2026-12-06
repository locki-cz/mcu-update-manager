# Security audit follow-up

Source: external static audit of d60718b, dated 2026-12-05.
This tracks remediation, not a declaration that the beta is safe to flash.
Hardware tests must be reported separately. No printer firmware was written during these changes.

| # | Finding | Status |
| --- | --- | --- |
| 1 | Cartographer USB physical targeting | Implemented locally; simulated targeting/chip/offset tests; hardware validation pending |
| 2 | USB-to-CAN conversion identity | Local remediation: runtime USB selection, original port, expiring conversion ID, baseline and unique interface-bound candidate, explicit user confirmation, chip/address check, 1M-only deployer; hardware validation pending |
| 3 | DFU application placement and erase | Local remediation: explicit application offset, no application mass erase, ARM ELF physical-load-address and binary-byte verification before writing; real build/hardware validation pending |
| 4 | Selected-interface CAN bitrate | Local remediation: selected-interface bitrate passed by API and recorded in manifest; build/flash fail closed on live mismatch; API 500k-on-can1 and missing/down-link regressions pass; hardware validation pending |
| 5 | Strict Kconfig and resolved-config validation | Local remediation: unsupported generator values rejected; exact assignment comparison, duplicate detection and DFU post-olddefconfig/pre-write checks; corrected Katapult LED/reset symbols; actual upstream-build/hardware verification pending |
| 6 | Saved vs live device identity | Local remediation: strict explicit confirmation and exact live transport/UUID/interface/serial matching in build and flash plans; no stored identity overwrite |
| 7 | Ephemeral DFU confirmations | Local remediation: DFU/BOOTSEL confirmations cannot be persisted; each write requires a fresh server-bound plan |
| 8 | CAN Katapult application address | Local remediation: installed MCU/application address checked against saved ELF/binary before CAN or USB-bridge Katapult writes; real builds/hardware pending |
| 9 | RP2040 exact targeting and offsets | Local remediation: selected BOOTSEL bus/address and physical port, UF2 family/address/block validation, no family-wide make flash, missing application offsets blocked; hardware pending |
| 10 | Cartographer revision and flavour selection | Local remediation: no chip-based revision guess, exact explicit revision and flavour, mixed revision/transport groups rejected; hardware pending |
| 11 | Supervised workers and recovery | Local remediation: independent systemd worker, durable queued/running/result journal, PID/start-time heartbeat, exclusive worker lock, graceful mixed-mode stop without killing flash children, explicit inspected-job recovery acknowledgement and no automatic replay. Simulated Moonraker-close test passes; real systemd/restart/power-loss tests pending |
| 12 | Runtime verification and last-good promotion | Local mitigation: no version-only failure-to-success reconciliation, runtime checks labelled connection-only, no automatic last-good promotion. Full-image runtime verification remains unavailable |
| 13 | Server-side confirmed flash plans | Local remediation: 120-second single-use token, command/identity/profile/source/artifact fingerprints, explicit server-plan dialog, recheck under operation lock before execution. End-to-end hardware and later write-boundary race validation pending |
| 14 | Device ID and workspace containment | Local remediation: strict device components and contained ordinary/DFU/Cartographer build/result/history/profile paths; symlinks beneath configured roots rejected before reading/writing; CLI pre-plan validation prevents error-handler writes outside roots |
| 15 | Log containment before reading | Local remediation: result and log symlink targets must remain inside device workspace before reading; outside-log regression passes |
| 16 | Kconfig override trust boundary | Local remediation: overrides are restricted to generated assignments or four explicit CAN compatibility assignments; tool/path symbols and conflicting settings rejected even when literal. Make expressions/newlines/directives and non-pin startup/LED strings rejected before Make; exact resolved-config comparison retained |
| 17 | Manifest integrity and stale artifacts | Local remediation: SHA/profile digest mandatory, stale current manifest invalidated before prepare, API plans bind configured source and binary/ELF hashes; executing CLI validates configured device/build/artifact/source roots and hashes before any flash/result-write side effects |
| 18 | Vendor CSV firmware path containment | Local remediation: vendor firmware must resolve beneath its firmware root; absolute/traversal/symlink escapes rejected |
| 19 | Privileged Aldis setup integrity | Local remediation: root executes only pinned archive copied and verified in private root-owned directory; existing user binary runs only as printer user in persistent agent service. Real installer test pending |
| 20 | Single-instance identity and running source | Local remediation: flash approval checks actual config/source, service MainPID and resolved running-host commit; mismatched automatic source and multi-instance service targets blocked. Hardware validation pending |
| 21 | Discovery/flash lock coordination | Local remediation: all API discovery/status/verify queries use the firmware lock; busy updates serve cached inventory without starting a scan; worker-owned legacy discovery avoids recursive locking; destructive flashtool -q fallback removed. Cached-status and nested-lock regressions pass |
| 22 | Isolated build output | Local remediation: current/selected normal builds and DFU builds use unique job config/log directories and source worktrees; published artifact paths are digest-addressed. DFU retains worktrees for inspection; storage-retention policy remains a non-flash-safety follow-up |
| 23 | Unknown operation statuses fail closed | Implemented locally; missing, planned and unknown terminal results are failures, with regression coverage |
| 24 | Restore prior service state | Local remediation for ordinary and Cartographer updates: persist prior state and stop intent before side effects, set recovery obligation before stop, do not start an originally inactive service. Worker journal records service state for each service-changing job |
| 25 | Atomic typed device mapping persistence | Local remediation: typed validation, empty-file handling, JSON/YAML-safe atomic fsync/replace persistence and read-modify-write lock. Concurrent confirmation regression passes |
| 26 | Installer rollback and uninstall scope | Local remediation: restrictive umask, foreign-component/service refusal, failed-project-install restoration, owned worker cleanup, UI ownership/hash receipt and verified pre-install UI restoration without config.json replacement. UI write failure and uninstall/retry failure-injection tests pass; dependencies remain intentionally preserved and real systemd installation tests pending |
| 27 | Frontend/backend compatibility gate | Local remediation: both sides require protocol 2 for mutations; old UI or backend cannot silently write. Matching release asset still needs publication after audit completion |
| 28 | Documented narrow sudo permissions | Documented in permissions.md; runtime DFU/BOOTSEL no longer runs user-built tools as root, normal service commands use sudo -n systemctl. Permission and conversion-path integration checks pending |
| 29 | Lock-file type and blocking safety | Local remediation: nonblocking no-follow open and regular-file fstat check; POSIX FIFO regression added (not runnable on Windows) |
| 30 | Redact credential-bearing Git URLs | Local remediation: remote URL userinfo/query/fragment stripped and embedded URLs in fetch errors redacted; broader log review pending |
| 31 | Checkout immutable compared revision | Local remediation: selected commits/worktree sources resolved once; tag-movement regression passes; local-branch return checked and restored to reviewed SHA on movement |
| 32 | Toast output escaping | Local remediation: dynamic board names, revision labels and detected serials HTML-escaped. Runtime frontend tests and bundle build passed; full TypeScript check blocked by build-environment dependency/type errors |
| 33 | Collect all tests and re-enumeration coverage | Local remediation: pytest collects the entire suite in CI; complete simulated Cartographer reset/re-enumeration/write workflow asserts the final physical target and refuses changed port/wrong offset. Synthetic ELF/UF2 tests cover written address bounds; real USB/systemd integration remains pending |
| 34 | Tool runtimes, path parsing and install checks | Local remediation: Klippy Python preferred with explicit current-runtime fallback; shell quoting round-trips literal arguments; Git describe uses consistent long format; Katapult existing paths require a usable Git checkout/flashtool/Makefile; installer validates path types |

## Validation Scope

These remediations are included in v0.1.1 Beta. They have not been deployed to a printer during this revision.
Local verification: 219 backend tests and 679 unittest subtests passed; three
POSIX-only lock tests were skipped on Windows. The Mainsail workspace passed 85
runtime unit tests and its Vite bundle build. Bundle inspection confirmed the
protocol gate, recovery action and toast escaping are present. Bash syntax and
`git diff --check` passed. Full TypeScript checking did not pass in the isolated
Mainsail workspace because of dependency/type errors; the bundle build explicitly
skipped that checker. Python 3.9 is added to CI but was not executed locally.
Unit tests and synthetic image checks are not a substitute for real MCU builds,
USB re-enumeration tests, installer failure injection, or physical flash validation.

Fluidd application type-check and production build passed, with 10 adapter runtime
tests and desktop/mobile panel/wizard checks using simulated devices. Another two
frontend-preparation tests passed separately. Actual Fluidd flashing still needs
hardware validation; full upstream test-project typing has separate Navigator/worker
errors and is not reported as passing.
No finding should be described as fully closed while its stated follow-up remains.

RP2040 transfer checks were compared with the upstream
[rp2040_flash implementation](https://github.com/Klipper3d/klipper/blob/master/lib/rp2040_flash/main.c)
and Katapult's [UF2 boot-signature generation](https://github.com/Arksine/katapult/blob/master/scripts/uf2_append_boot_signature.py).
The host tool accepts explicit bus/address arguments and may return zero without
finding a device; the manager therefore also requires matching transfer output.
