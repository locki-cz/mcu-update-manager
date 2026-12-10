import { Component, Vue, Watch } from 'vue-property-decorator'
import McuEngine from '../services/FirmwareController'


import { version } from '../../package.json'
import { connection } from '../connection'
import { HashRouter, devicePath, type DeviceTab } from '../router'
import { setupDraft } from './setup-draft'
import { mdiChip, mdiHistory, mdiLayersOutline, mdiCogOutline, mdiArrowLeft, mdiMenu, mdiRadar, mdiPlus,
  mdiRefresh, mdiDownload, mdiMagnify, mdiCheckCircleOutline, mdiAlertOutline, mdiArrowUpBoldCircleOutline,
  mdiShieldCheckOutline, mdiLinkVariant, mdiFileDocumentOutline, mdiChevronRight, mdiChevronDown,
  mdiUndoVariant, mdiClose, mdiOpenInNew, mdiFlagOutline, mdiLogout, mdiSourceBranch } from '@mdi/js'

type Engine = InstanceType<typeof McuEngine>
type Device = Engine['devices'][number]
type Profile = NonNullable<NonNullable<Engine['status']>['profile_catalog']>[number]
interface HistoryDevice { name: string; status: string; message?: string; before_version?: string; target_version?: string }
interface HistoryEvent { id: string; source: string; action: string; status: string; device_id?: string; started_at?: string;
  completed_at?: string; error?: string; before_version?: string; target_ref?: string; profile_id?: string; devices?: HistoryDevice[];
  messages?: Array<{ device?: string; message: string }> }
@Component
export default class WorkspaceStore extends Vue {
  appVersion = version
  connection = connection
  state = connection.state
  icons = { chip: mdiChip, history: mdiHistory, profiles: mdiLayersOutline, settings: mdiCogOutline, back: mdiArrowLeft,
    menu: mdiMenu, scan: mdiRadar, add: mdiPlus, refresh: mdiRefresh, download: mdiDownload, search: mdiMagnify,
    check: mdiCheckCircleOutline, warning: mdiAlertOutline, update: mdiArrowUpBoldCircleOutline, shield: mdiShieldCheckOutline,
    link: mdiLinkVariant, log: mdiFileDocumentOutline, chevron: mdiChevronRight, down: mdiChevronDown, rollback: mdiUndoVariant,
    close: mdiClose, external: mdiOpenInNew, flag: mdiFlagOutline, logout: mdiLogout, branch: mdiSourceBranch }
  navigation = [{ id: 'devices', label: 'Devices', icon: mdiChip }, { id: 'klipper', label: 'Klipper / Kalico', icon: mdiSourceBranch }, { id: 'history', label: 'History', icon: mdiHistory },
    { id: 'profiles', label: 'Hardware profiles', icon: mdiLayersOutline }, { id: 'settings', label: 'Settings', icon: mdiCogOutline }]
  router = new HashRouter()
  get route() { return this.router.state.route }
  get view(): string { return this.route.page }
  core: Engine | null = null
  mobileNav = false
  settingsSections: Array<'klipper' | 'katapult'> = ['klipper', 'katapult']
  selectedDeviceId = ''
  hardwareChecked = false
  logTitle = 'Operation log'
  logText = ''
  events: HistoryEvent[] = []
  selectedEventId = ''
  historyLoading = false
  historyError = ''
  historyScope = ''
  historyDevice = ''
  historyResult = ''
  historySearch = ''
  profileVendor = ''
  profileSearch = ''
  includeReferences = false
  selectedProfileId = ''
  username = ''
  password = ''
  loginError = ''
  loggingIn = false
  private refreshTimer: ReturnType<typeof setInterval> | null = null
  private disposeEvents: (() => void) | null = null
  private agentRefresh: ReturnType<typeof setTimeout> | null = null
  private draftRestored = false
  private logRequest = 0
  get draftKey() { return 'mcu-manager-setup:' + this.connection.prefix }
  get draftChoices() { return this.core ? { vendor: this.core.wizardVendor, profileId: this.core.wizardProfileId, target: this.core.wizardTarget, stage: this.core.wizardStage, applicationMode: this.core.wizardApplicationMode, resumeJobId: this.core.wizardResumeJobId } : null }
  @Watch('core.status') restoreDraft() {
    if (!this.core || this.draftRestored || !this.profiles.length) return
    this.draftRestored = true
    try {
      const saved = setupDraft(JSON.parse(sessionStorage.getItem(this.draftKey) || 'null'))
      const profile = saved && this.profiles.find(profile => profile.id === saved.profileId && profile.vendor === saved.vendor)
      if (!saved || !profile) return
      this.core.wizardVendor = saved.vendor
      this.core.wizardProfileId = saved.profileId
      this.$nextTick(() => {
        if (this.core && this.core.wizardTargets.some(item => item.value === saved.target)) this.core.wizardTarget = saved.target
        if (this.core) {
          this.core.wizardStage = saved.stage || 0
          this.core.wizardApplicationMode = saved.applicationMode === true && this.core.wizardUsbSupported
          this.core.wizardResumeJobId = saved.resumeJobId || ''
          this.core.wizardConfirmed = false
          void this.core.restoreWizardResume()
        }
      })
    } catch { /* Missing or invalid session storage is not a firmware error. */ }
  }
  @Watch('draftChoices', { deep: true }) saveDraft() {
    if (!this.draftRestored || !this.core) return
    try { sessionStorage.setItem(this.draftKey, JSON.stringify(this.draftChoices)) } catch { /* In-memory setup still works. */ }
  }

  get ready(): boolean { return this.state.protocol === 2 && this.state.worker }
  get blocked(): boolean { return connection.blocked || !this.ready }
  get writeBlockReason(): string {
    if (this.connection.demo) return 'Read-only demo. Firmware operations are disabled.'
    if (!this.state.connected) return 'Moonraker is disconnected. Reconnect before changing firmware.'
    if (!this.ready) return 'The matching MCU Manager backend and operation worker must be available.'
    if (['printing', 'paused'].includes(this.state.printState)) return 'The printer is printing or paused. Firmware changes are blocked.'
    if (this.blocked) return 'The printer state is unknown or stale. Wait for a fresh idle-state report.'
    return ''
  }
  get busy(): boolean { return !!(this.core?.busy || this.core?.aldisRunning) }
  get pageTitle(): string { return this.navigation.find(item => item.id === this.view)?.label || ({ overview: 'Overview', device: this.route.id || 'Device', 'add-device': 'Add device', activity: 'Activity', 'profile-editor': 'Hardware profile', review: 'Review operation', login: 'Sign in' } as Record<string, string>)[this.view] || 'Page not found' }
  get printerUrl(): string { return (connection.prefix || '') + '/' }
  get devices(): Device[] { return this.core?.devices || [] }
  get availableUpdates(): number { return this.devices.filter(device => this.isUpdate(device)).length }
  get hardwareReviews(): number { return this.devices.filter(device => !device.confirmed_by_user).length }
  get selectedDevice(): Device | undefined { return this.devices.find(device => device.id === (this.route.page === 'device' ? this.route.id : this.selectedDeviceId)) }
  get selectedProfile(): Profile | undefined { return this.selectedDevice && this.core?.selectedCatalogProfile(this.selectedDevice) }
  get profiles(): Profile[] { return this.core?.status?.profile_catalog || [] }
  get catalogSelection(): Profile | undefined { return this.filteredProfiles.find(profile => profile.id === this.selectedProfileId) || this.filteredProfiles[0] }
  get vendorFilters() { return [{ text: 'All manufacturers', value: '' }, ...[...new Set(this.profiles.map(profile => profile.vendor || 'Other'))].sort().map(value => ({ text: value, value }))] }
  get filteredProfiles(): Profile[] {
    return this.profiles.filter(profile => (!this.profileVendor || profile.vendor === this.profileVendor) &&
      (this.includeReferences || profile.verification?.ready || profile.custom_template || profile.vendor === 'Cartographer') &&
      `${profile.name} ${profile.vendor} ${profile.settings?.klipper?.processor}`.toLowerCase().includes((this.profileSearch || '').toLowerCase()))
  }
  get deviceFilters() { return [{ text: 'All devices', value: '' }, ...this.devices.map(device => ({ text: device.id, value: device.id }))] }
  get filteredEvents(): HistoryEvent[] {
    return this.events.filter(event => (!this.historyDevice || event.device_id === this.historyDevice || event.devices?.some(device => device.name === this.historyDevice || device.name === `mcu ${this.historyDevice}`)) &&
      (!this.historyResult || (this.historyResult === 'failed' ? event.status !== 'ok' : event.status === 'ok')) &&
      JSON.stringify(event).toLowerCase().includes((this.historySearch || '').toLowerCase()))
  }
  get selectedEvent(): HistoryEvent | undefined { return this.filteredEvents.find(event => event.id === this.selectedEventId) || this.filteredEvents[0] }

  start() {
    this.router.start()
    this.core = new McuEngine({ parent: this })
    if (this.state.connected) this.core.start()
    this.disposeEvents = connection.onEvent(method => {
      if (['notify_agent_event', 'notify_klippy_ready'].includes(method) && !this.agentRefresh) {
        this.agentRefresh = setTimeout(() => { this.agentRefresh = null; void this.core?.refreshAldisStatus(); if (this.view === 'history') void this.loadHistory() }, 500)
      }
    })
    this.refreshTimer = setInterval(() => {
      if (!this.state.connected || !this.core) return
      if (!this.busy && !this.core.loading) void this.core.refresh()
      if (this.view === 'history') void this.loadHistory()
    }, 10000)
  }
  beforeDestroy() { this.router.stop(); this.core?.$destroy(); if (this.refreshTimer) clearInterval(this.refreshTimer); if (this.agentRefresh) clearTimeout(this.agentRefresh); this.disposeEvents?.() }
  navigate(view: string) { this.router.go(view); this.mobileNav = false }
  deviceTab(tab: DeviceTab) { if (this.selectedDevice) this.navigate(devicePath(this.selectedDevice.id, tab)) }
  async scan() { await this.core?.refresh(true) }
  selectDevice(id: string) { this.selectedDeviceId = id; this.navigate(devicePath(id)); this.hardwareChecked = false }
  connectionLabel(device: Device): string { return `${(device.transport || 'unknown').toUpperCase()}${device.can_interface ? ` · ${device.can_interface}` : ''}` }
  modeLabel(value: unknown): string { const labels: Record<string, string> = { usb: 'USB', canbus: 'CAN', usb_to_canbus_bridge: 'USB-CAN bridge' }; return typeof value === 'string' ? labels[value] || value : '' }
  isUpdate(device: Device): boolean { return !!this.core && (this.core.aldisCanUpdate(device) || this.core.canUpdateLegacy(device)) }
  updateDevice(device: Device) { if (this.blocked || this.busy) return; if (this.core?.aldisCanUpdate(device)) void this.core.updateWithAldis(device); else void this.core?.updateLegacy(device) }
  openSettings(device: Device) {
    this.selectDevice(device.id)
    const options = this.core?.hardwareProfileOptions(device) || []
    if (!this.core?.selectedHardwareProfile(device) && options.length === 1) this.core?.setSelectedHardwareProfile(device, options[0].value)
    this.hardwareChecked = false
    this.deviceTab('hardware')
  }
  chooseProfile(id: string) { if (this.selectedDevice) this.core?.setSelectedHardwareProfile(this.selectedDevice, id); this.hardwareChecked = false }
  async confirmHardware() {
    if (this.blocked || this.busy || !this.hardwareChecked || !this.selectedDevice || !this.core?.canConfirmHardwareProfile(this.selectedDevice)) return
    await this.core.confirmDevice(this.selectedDevice)
    if (!this.core.errorMessage) this.deviceTab('overview')
  }
  connectionSnippet(device: Device): string { return device.transport === 'can' ? `[mcu ${device.id === 'mcu' ? '' : device.id}]\ncanbus_uuid: ${device.canbus_uuid || ''}\ncanbus_interface: ${device.can_interface || 'can0'}`.replace('[mcu ]', '[mcu]') : `[mcu ${device.id}]\nserial: ${device.serial || ''}` }
  async copyConnection() { if (!this.selectedDevice) return; try { await navigator.clipboard.writeText(this.selectedDevice.printer_cfg_snippet || this.connectionSnippet(this.selectedDevice)); this.state.notice = 'Connection block copied.' } catch { this.state.notice = 'Clipboard unavailable; select and copy the connection block.' } }
  async openLog(device: Device) { this.navigate(devicePath(device.id, 'logs')); await this.loadDeviceLog(device) }
  async loadDeviceLog(device: Device) {
    const request = ++this.logRequest
    this.logTitle = `${device.id} · Operation log`; this.logText = 'Loading…'
    try { const log = await connection.json<{ content: string }>(`/machine/mcu-update-manager/log?device_id=${encodeURIComponent(device.id)}`); if (request === this.logRequest && this.route.id === device.id) this.logText = log.content }
    catch (error) { if (request === this.logRequest && this.route.id === device.id) this.logText = error instanceof Error ? error.message : 'Log unavailable' }
  }
  async loadHistory() { if (this.historyLoading || !this.state.connected) return; this.historyLoading = true; try { const result = await connection.json<{ events: HistoryEvent[]; scope: string; warning?: string }>('/machine/mcu-update-manager/history'); if (!Array.isArray(result.events)) throw new Error('Invalid history response'); this.events = result.events; this.historyScope = result.scope; this.historyError = result.warning || '' } catch (error) { this.historyError = error instanceof Error ? error.message : 'History unavailable' } finally { this.historyLoading = false } }
  eventTime(event: HistoryEvent): string { return event.completed_at || event.started_at || '' }
  dateTime(value?: string): string { return value && Number.isFinite(Date.parse(value)) ? new Date(value).toLocaleString() : 'Time not recorded' }
  day(value: string): string { return value && Number.isFinite(Date.parse(value)) ? new Date(value).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : 'Time not recorded' }
  time(value: string): string { return value && Number.isFinite(Date.parse(value)) ? new Date(value).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' }) : '—' }
  transition(before?: string, after?: string): string { return before || after ? `${before || 'Not recorded'} → ${after || 'Not recorded'}` : 'Versions not recorded' }
  eventTitle(event: HistoryEvent): string { if (event.action === 'update_all') return `Update All · ${event.devices?.length || 0} MCUs`; if (event.action === 'switch_firmware_ref') return 'Host source changed'; const labels: Record<string, string> = { flash: 'Firmware flash', build: 'Firmware build', legacy_update: 'Legacy firmware update', dfu_flash: 'DFU / bootloader flash', update: 'Firmware update', verify: 'Connection check' }; return `${event.device_id ? event.device_id + ' · ' : ''}${labels[event.action] || event.action}` }
  eventDevice(event: HistoryEvent): string { const name = event.device_id || event.devices?.[0]?.name || ''; return this.devices.find(device => device.id === name || `mcu ${device.id}` === name)?.id || '' }
  deviceHistory(id: string) { this.historyDevice = id; this.navigate('history') }
  openVersions(id: string) { this.navigate(devicePath(id, 'firmware')) }
  historyLog(event: HistoryEvent) { this.selectedEventId = event.id; this.navigate('activity/' + encodeURIComponent(event.id)) }
  exportHistory() { const url = URL.createObjectURL(new Blob([JSON.stringify({ scope: this.historyScope, events: this.filteredEvents }, null, 2)], { type: 'application/json' })); const link = document.createElement('a'); link.href = url; link.download = 'mcu-operation-history.json'; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000) }
  safeSources(profile: Profile): string[] { return (profile.settings?.sources || []).filter(value => { try { const url = new URL(value); return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password } catch { return false } }) }
  sourceTitle(value: string): string { try { return new URL(value).hostname + decodeURIComponent(new URL(value).pathname) } catch { return value } }
  issueLink(profile: Profile): string { const body = `## Hardware\nProfile: ${profile.id}\nBoard: ${profile.name}\nProcessor: ${profile.settings?.klipper?.processor || 'Please specify'}\n\n## Official documentation\n${this.safeSources(profile).join('\n')}\n\n## Problem / proposed correction\n\n## Flashing instructions for this exact revision\n1. Enter DFU/BOOTSEL/Katapult:\n2. Initial firmware / bootloader:\n3. Remove BOOT jumper and reconnect:\n4. Install application and verify:\n\n## Evidence\nAttach the relevant .config files or menuconfig screenshots. Review all attachments for private data.\n`; return `https://github.com/locki-cz/mcu-update-manager/issues/new?title=${encodeURIComponent('Profile: ' + (profile.name || profile.id))}&body=${encodeURIComponent(body)}` }
  setTheme(dark: boolean) { this.$vuetify.theme.dark = dark; try { localStorage.setItem('mcu-manager-theme', dark ? 'dark' : 'light') } catch { /* Theme remains in memory. */ } }
  async signIn() { this.loggingIn = true; this.loginError = ''; try { await connection.login(this.username, this.password) } catch (error) { this.loginError = error instanceof Error ? error.message : 'Sign-in failed' } finally { this.password = ''; this.loggingIn = false } }
  get bulkBlockedReason(): string {
    if (this.busy) return 'Another firmware operation is in progress.'
    if (this.blocked) return this.writeBlockReason
    if (this.core?.aldisUpdateCandidates.length) return ''
    if (this.devices.some(device => this.core?.canUpdateLegacy(device))) return 'Legacy firmware requires an individual update with its confirmed hardware profile.'
    return 'No MCU is eligible for an Aldis bulk update. Check individual device details.'
  }
  @Watch('state.connected') onConnected(value: boolean) { if (value) void this.core?.refresh() }
  private reviewReturnPath = 'devices'
  private editorReturnPath = 'profiles'
  @Watch('core.setupOpen') onSetup(value: boolean, previous: boolean) { if (value && !this.core?.restoringOperation && !this.core?.refreshPromise) this.navigate('add-device'); else if (!value && previous && this.view === 'add-device') this.navigate('devices') }
  @Watch('core.profileEditorOpen') onProfileEditor(value: boolean, previous: boolean) { if (value) { this.editorReturnPath = this.route.path; this.navigate('profiles/new') } else if (previous && this.view === 'profile-editor') this.navigate(this.editorReturnPath) }
  openReview(kind: string) { if (this.view !== 'review') this.reviewReturnPath = this.route.path; this.navigate('review/' + kind) }
  @Watch('core.reviewOpen') onConfirmation(value: boolean, previous: boolean) { if (value) this.openReview('confirmation'); else if (previous && this.route.review === 'confirmation') this.navigate(this.reviewReturnPath) }
  @Watch('core.updateReviewOpen') onUpdateReview(value: boolean, previous: boolean) { if (value) this.openReview('update'); else if (previous && this.route.review === 'update') this.navigate(this.reviewReturnPath) }
  @Watch('core.bulkReviewOpen') onBulkReview(value: boolean, previous: boolean) { if (value) this.openReview('bulk'); else if (previous && this.route.review === 'bulk') this.navigate(this.reviewReturnPath) }
  @Watch('core.operationOpen') onOperation(value: boolean, previous: boolean) { if (this.core?.restoringOperation || this.core?.refreshPromise) return; if (value) this.navigate('activity/' + encodeURIComponent(this.core?.activeOperationId || 'current')); else if (previous && this.view === 'activity') this.navigate('devices') }
  @Watch('core.operationJobId') onJob(id: string) { if (id && this.view === 'activity' && this.route.id === 'current') this.router.go('activity/' + encodeURIComponent(id), true) }
  @Watch('core.aldisRunId') onAldisRun() { if (this.core?.operationKind === 'aldis' && this.view === 'activity' && this.route.id === 'current') this.router.go('activity/' + encodeURIComponent(this.core.activeOperationId), true) }
  @Watch('route.path') onRouteChanged(path: string, previous: string) {
    this.hardwareChecked = false
    if (this.core) {
      if (this.view === 'add-device') this.core.setupOpen = true
      else if (this.view !== 'review' && this.view !== 'profile-editor') this.core.setupOpen = false
      if ((previous?.startsWith('add-device') && this.view !== 'review') || (previous?.startsWith('review/') && this.core.reviewResolver)) this.core.wizardConfirmed = false
      if (this.route.review !== 'confirmation') this.core.resolveConfirmation(false)
      if (this.route.review !== 'update') { this.core.updateReviewOpen = false; this.core.singleUpdateConfirmed = false; this.core.singleUpdatePlanToken = '' }
      if (this.route.review !== 'bulk') { this.core.bulkReviewOpen = false; this.core.updateAllConfirmed = false }
    }
    if (this.route.page === 'device' && this.route.tab === 'logs' && this.selectedDevice) void this.loadDeviceLog(this.selectedDevice)
  }
  get hardwareSignature() { return JSON.stringify([this.selectedDevice?.id, this.selectedProfile?.id, this.selectedProfile?.settings]) }
  @Watch('hardwareSignature') onHardwareChanged() { this.hardwareChecked = false }
  @Watch('selectedDevice') onDeviceAvailable() { if (this.route.tab === 'logs' && this.selectedDevice) void this.loadDeviceLog(this.selectedDevice) }
  @Watch('view') onViewChanged() { if (this.view === 'history') void this.loadHistory() }
}
