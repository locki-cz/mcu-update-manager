const previous = 'v2026.12.00-1'
const target = 'v2026.12.00-3'
const revisions = [
  { kind: 'current', label: `Current (${target})`, value: 'current', ref: 'c'.repeat(40) },
  { kind: 'branch', label: 'Branch main', value: 'main', ref: 'main' },
  ...[['c', target, 'Update USB reconnect handling'], ['b', 'v2026.12.00-2', 'Improve temperature reporting'], ['a', previous, 'Adjust CAN startup timing']].map(([sha, version, subject]) => ({ kind: 'commit', label: `${version} · ${subject}`, version, subject, value: sha.repeat(40), ref: sha.repeat(40) })),
  { kind: 'tag', label: 'v2026.12.00', value: 'v2026.12.00', ref: 'v2026.12.00' },
]
const rows = [
  ['mcu', 'Manta M8P V2.0 USB-CAN bridge', 'STM32H723', 'stm32h723xx', 'can', 'usb_to_canbus_bridge'],
  ['ebb', 'BTT EBB36 Gen2', 'STM32G0B1', 'stm32g0b1xx', 'can', 'canbus'],
  ['cartographer', 'Cartographer v4', 'STM32G431', 'stm32g431xx', 'can', 'canbus'],
  ['ouroboros', "Isik's Tech Ouroboros USB", 'STM32H723', 'stm32h723xx', 'usb', 'usb'],
]
const profiles = rows.map(([id, name, processor, chip, transport, communication]) => ({
  id, name, vendor: id === 'ouroboros' ? "Isik's Tech" : id === 'cartographer' ? 'Cartographer' : 'BigTreeTech',
  family: id === 'mcu' ? 'mainboard' : 'toolhead', chips: [chip], transports: [transport],
  verification: { ready: id !== 'cartographer', reasons: id === 'cartographer' ? ['Vendor firmware is not a local build'] : [] }, custom_template: id !== 'cartographer',
  supports_klipper: id !== 'cartographer', supports_dfu: id !== 'cartographer', supports_katapult: id !== 'cartographer',
  settings: { klipper: id === 'cartographer' ? {} : { architecture: 'stm32', processor, communication, clock_reference: '25MHz crystal',
    bootloader_offset: '128KiB', can_rx_pin: 'PD0', can_tx_pin: 'PD1', can_bitrate: '1000000', usb_pins: 'PA11/PA12' },
    katapult: id === 'cartographer' ? {} : { architecture: 'stm32', processor, communication: 'usb', application_start_offset: '128KiB' },
    update_method: id === 'cartographer' ? 'cartographer_prebuilt_bin' : 'katapult',
    sources: ['https://canbus.esoterical.online/'] },
  initial_flash: { dfu_vid_pid: '0483:df11', physical_steps: ['Use the BOOT procedure documented for this exact board revision.',
    'Connect USB and scan for the DFU device.'], after_katapult_steps: ['Remove the BOOT jumper fitted for DFU, then reconnect the required interface.'] },
  targets: [{ kind: 'katapult', communication: 'usb', label: 'Katapult (USB)' }],
}))
const devices = rows.map(([id, name, , chip, transport], index) => ({
  id, name: id, detected_chip: chip, transport, firmware_version: id === 'cartographer' ? 'CARTOGRAPHER v4 6.2.0' : previous,
  confirmed_profile: id, confirmed_by_user: true, confirmation_status: 'confirmed',
  vendor_firmware: id === 'cartographer' ? { manager: 'cartographer', status: 'ok', current_version: '6.2.0', protocol: 'CAN',
    probe_version: 'v4', hardware: { generation: 'v4', revision: null, configured_accelerometer: 'ADXL345', accelerometer_status: 'configured' },
    selected: { version: '6.2.0' }, available_versions: [
      { version: '6.3.0', label: 'Cartographer v4 6.3.0', firmware: { full: {}, lite: {} } },
      { version: '6.2.0', label: 'Cartographer v4 6.2.0', firmware: { full: {} } },
    ], can_to_usb: { available_versions: [{ version: '6.2.0' }] } } : undefined,
  config_source: { file: 'printer.cfg', line: index * 3 + 1 }, can_interface: transport === 'can' ? 'can0' : undefined,
  canbus_uuid: transport === 'can' ? `01234567890${index}` : undefined,
  serial: transport === 'usb' ? '/dev/serial/by-id/usb-Klipper_demo-if00' : undefined,
  actions: { can_build: id !== 'cartographer', can_flash: id !== 'cartographer', can_verify: true, vendor_managed: id === 'cartographer',
    vendor_flash_ready: id === 'cartographer', cartographer_can_to_usb_ready: id === 'cartographer' },
  artifact_history: id === 'cartographer' ? [] : [{ ref: 'saved-demo', label: previous, exists: true, created_at: '2026-12-06T18:42:00Z' }],
  last_operation: id === 'ouroboros' ? { action: 'flash', status: 'ok', completed_at: '2026-12-06T18:42:13Z',
    log_tail: '18:42:11  ouroboros: programming complete\n18:42:12  ouroboros: MCU reconnected\n18:42:13  Klipper service restored' } : undefined,
}))
const history = { scope: 'Illustrative data. No printer is connected in demo mode.', warning: '', events: [
  { id: 'demo-all', source: 'aldis', action: 'update_all', status: 'ok', device_id: '', started_at: '2026-12-07T10:24:00',
    completed_at: '', devices: ['mcu', 'ebb', 'ouroboros'].map(name => ({ name, status: 'updated', before_version: previous, target_version: target })),
    messages: [{ device: 'mcu', message: 'Programming complete' }] },
  { id: 'demo-host', source: 'manager', action: 'switch_firmware_ref', status: 'ok', device_id: '',
    started_at: '2026-12-07T10:18:00', completed_at: '2026-12-07T10:19:00', before_version: previous, target_ref: target },
  { id: 'demo-usb', source: 'manager', action: 'flash', status: 'ok', device_id: 'ouroboros',
    started_at: '2026-12-06T18:42:00', completed_at: '2026-12-06T18:42:13', before_version: 'v2026.12.00-0', target_ref: previous },
  { id: 'demo-fail', source: 'manager', action: 'flash', status: 'failed', device_id: 'ouroboros',
    started_at: '2026-12-06T17:12:00', completed_at: '2026-12-06T17:12:45', error: 'USB reconnect timed out' },
] }

export function demoFetch(path: string, init?: RequestInit): Response {
  const isStatus = path === '/server/extensions/request' && JSON.parse(String(init?.body || '{}')).method === 'status'
  const method = init?.method?.toUpperCase() || 'GET'
  const isComparison = path === '/machine/mcu-update-manager/compare_firmware_ref'
  if (!['GET', 'HEAD'].includes(method) && !(method === 'POST' && (isStatus || isComparison))) return new Response(JSON.stringify({ error: { message: 'Demo mode is read-only. No command was sent.' } }), { status: 403 })
  let result: unknown = {}
  if (path.includes('/mcu-update-manager/status')) result = { devices, profile_catalog: profiles, firmware_source: { ref: 'current', repositories: {
    active_source: 'klipper', default_project: 'kalico', sources: [{ name: 'klipper', project: 'kalico', version: target, branch: 'main', full_head: 'c'.repeat(40), remote: 'https://github.com/KalicoCrew/kalico.git', tracked_dirty: false }],
    version_options: revisions, update_available: false } }, discovery: { scanned_at: '2026-12-07T10:30:00Z' } }
  else if (isComparison) {
    const ref = JSON.parse(String(init?.body || '{}')).firmware_ref
    const selected = /^[a-f0-9]{40}$/.test(ref) ? ref : ref === 'main' ? 'c'.repeat(40) : 'a'.repeat(40)
    result = { comparison: { current: 'c'.repeat(40), selected, removed: selected === 'c'.repeat(40) ? { count: 0, commits: [] } : { count: 2, commits: ['cccccccccccc Update USB reconnect handling', 'bbbbbbbbbbbb Improve temperature reporting'] }, added: { count: 0, commits: [] } } }
  }
  else if (path.endsWith('/protocol')) result = { api_version: 2, worker_ready: true }
  else if (path.endsWith('/history')) result = history
  else if (path.endsWith('/operation')) result = { status: 'idle', job: null, operation: null }
  else if (path === '/server/extensions/list') result = { agents: [{ name: 'aldis' }] }
  else if (isStatus) result = { api_version: 1, host: { software_version: target }, blocker: null, run: null,
    mcus: devices.map(device => ({ name: device.id === 'mcu' ? 'mcu' : `mcu ${device.id}`, state: device.id === 'cartographer' ? 'current' : 'update_available', actions: device.id === 'cartographer' ? [] : ['update'] })) }
  else if (path.startsWith('/machine/mcu-update-manager/log')) result = { content: 'Demo log: programming complete; MCU reconnected.', filename: 'demo.log' }
  return new Response(JSON.stringify({ result }), { status: 200 })
}
