<template>
  <v-app>
    <div class="workspace" :class="{ 'nav-open': mobileNav }">
      <aside class="navigation" aria-label="Main navigation">
        <div class="brand"><img class="mcu-icon brand-icon" :src="'./mcu-icon.png'" alt=""><span>MCU Update<br>Manager</span></div>
        <nav><a v-for="item in navigation" :key="item.id" :href="'#' + item.id" :class="{ active: view === item.id }" @click.prevent="navigate(item.id)">
          <img v-if="item.id === 'devices'" class="mcu-icon" :src="'./mcu-icon.png'" alt=""><v-icon v-else size="22">{{ item.icon }}</v-icon><span>{{ item.label }}</span></a></nav>
        <a class="back-link" :href="printerUrl"><v-icon size="20">{{ icons.back }}</v-icon>Back to printer</a>
      </aside>
      <div v-if="mobileNav" class="nav-scrim" @click="mobileNav = false" />
      <div class="workspace-main">
        <header class="topbar">
          <v-btn icon class="mobile-menu" aria-label="Open navigation" @click="mobileNav = !mobileNav"><v-icon>{{ icons.menu }}</v-icon></v-btn>
          <strong>{{ state.hostname || 'Printer' }}</strong><span class="printer-state" :class="{ good: state.connected && state.printState === 'standby' }"><i />{{ state.connected ? state.printState : 'Disconnected' }}</span>
          <span class="host-version">{{ state.app }} {{ state.hostVersion }}</span><span v-if="connection.demo" class="demo-tag">Read-only demo</span>
        </header>
        <main>
          <div class="page-heading"><h1>{{ pageTitle }}</h1><div class="page-tools">
            <template v-if="view === 'devices'">
              <v-btn small outlined color="primary" :loading="core && core.loading" :disabled="!core || busy || (blocked && !connection.demo)" @click="scan"><v-icon left small>{{ icons.scan }}</v-icon>Scan</v-btn>
              <v-btn small outlined color="primary" :disabled="!core || busy || (blocked && !connection.demo)" @click="core?.openDeviceWizard()"><v-icon left small>{{ icons.add }}</v-icon>Add device</v-btn>
            </template>
            <template v-if="view === 'history'"><v-btn icon title="Refresh history" aria-label="Refresh history" :loading="historyLoading" @click="loadHistory"><v-icon>{{ icons.refresh }}</v-icon></v-btn><v-btn small outlined :disabled="!events.length" @click="exportHistory"><v-icon left small>{{ icons.download }}</v-icon>Export</v-btn></template>
            <v-btn v-if="view === 'profiles'" small outlined color="primary" :disabled="!core || blocked || busy" @click="core?.openCustomProfile()"><v-icon left small>{{ icons.add }}</v-icon>Custom profile</v-btn>
          </div></div>

          <v-alert v-if="state.error && !state.needsLogin" dense text type="error">{{ state.error }}</v-alert>
          <v-alert v-if="core && core.errorMessage" dense text type="error" dismissible @input="core.errorMessage = ''">{{ core.errorMessage }}</v-alert>
          <v-alert v-if="state.connected && !ready && !state.needsLogin" dense text type="warning">{{ state.protocol !== 2 ? 'The matching MCU Manager backend is not available.' : 'The firmware worker is not ready. Firmware changes are blocked.' }}</v-alert>

          <section v-if="view === 'devices' && core" class="devices-view split-view" :class="{ 'has-selection': detailOpen }">
            <div class="inventory">
              <div class="device-table" role="table" aria-label="MCU devices">
                <div class="device-table-head" role="row"><span>Device</span><span>Connection</span><span>Installed → Target</span><span /></div>
                <div v-for="device in devices" :key="device.id" class="device-row" :class="{ selected: device.id === selectedDevice?.id }" role="row" tabindex="0" @click="selectDevice(device.id)" @keydown.enter="selectDevice(device.id)">
                  <div class="device-identity"><img class="mcu-icon" :src="'./mcu-icon.png'" alt=""><div><strong>{{ device.id }}</strong><span>{{ core.basicHardwareName(device) }}</span></div></div>
                  <div class="device-connection">{{ connectionLabel(device) }}</div>
                  <div class="device-version">{{ core.basicVersionText(device) }}</div>
                  <div class="device-action" @click.stop>
                    <span v-if="core.aldisDevice(device)?.state === 'current'" class="current-status"><v-icon small color="success">{{ icons.check }}</v-icon>Up to date</span>
                    <v-btn v-else-if="isUpdate(device)" small outlined color="primary" :disabled="blocked || busy" @click="updateDevice(device)"><v-icon small left>{{ icons.update }}</v-icon>Update</v-btn>
                    <v-btn v-else-if="core.isDfuDevice(device)" small outlined color="primary" :disabled="busy" @click="core.openDeviceWizard(device.id)">Set up</v-btn>
                    <v-btn v-else-if="!device.confirmed_by_user" small text color="warning" @click="openSettings(device)">Review hardware</v-btn>
                    <v-btn v-else-if="core.aldisCanDowngrade(device)" small outlined color="warning" :disabled="blocked || busy" @click="core.downgradeWithAldis(device)">Review downgrade</v-btn>
                    <span v-else class="muted">{{ device.firmware_version ? 'View details' : 'Not connected' }}</span>
                  </div>
                </div>
                <div v-if="!devices.length" class="empty-state"><v-icon size="36">{{ icons.chip }}</v-icon><h2>{{ core && core.loading ? 'Loading devices' : 'No devices available' }}</h2><p>{{ state.connected ? 'No MCU inventory has been returned.' : 'Waiting for Moonraker.' }}</p><v-btn v-if="core" small outlined color="primary" :disabled="busy || (blocked && !connection.demo)" @click="scan">Scan</v-btn></div>
              </div>
              <footer v-if="core && devices.length" class="inventory-actions"><v-btn outlined color="primary" :disabled="blocked || busy || !core.aldisUpdateCandidates.length" @click="core.openUpdateAllDialog()"><v-icon left small>{{ icons.warning }}</v-icon>Update all eligible MCU</v-btn><v-btn text color="primary" @click="navigate('history')"><v-icon left small>{{ icons.history }}</v-icon>History</v-btn></footer>
            </div>
            <aside v-if="selectedDevice && core" class="inspector" :class="{ 'mobile-detail': detailOpen }">
              <v-btn icon class="detail-back" aria-label="Close device details" @click="detailOpen = false"><v-icon>{{ icons.back }}</v-icon></v-btn>
              <h2>{{ selectedDevice.id }}</h2><p>{{ core.basicHardwareName(selectedDevice) }}</p>
              <v-tabs v-model="detailTab" background-color="transparent" height="42"><v-tab>Overview</v-tab><v-tab>Versions</v-tab></v-tabs>
              <div v-if="detailTab === 0">
                <dl class="details"><dt>Processor</dt><dd>{{ selectedDevice.detected_chip || 'Unknown' }}</dd><dt>Mode</dt><dd>{{ modeLabel(selectedProfile?.settings?.klipper?.communication) || selectedDevice.transport }}</dd><dt>Interface</dt><dd>{{ selectedDevice.can_interface || (selectedDevice.transport === 'usb' ? 'USB' : '—') }}</dd><dt>CAN bitrate</dt><dd>{{ selectedProfile?.settings?.klipper?.can_bitrate || 'Not recorded' }}</dd><dt>Hardware profile</dt><dd>{{ selectedProfile?.name || 'Not selected' }}</dd></dl>
                <div class="hardware-status" :class="{ good: selectedDevice.confirmed_by_user }"><v-icon :color="selectedDevice.confirmed_by_user ? 'success' : 'warning'">{{ selectedDevice.confirmed_by_user ? icons.shield : icons.warning }}</v-icon>{{ selectedDevice.confirmed_by_user ? 'Hardware confirmed' : 'Hardware confirmation required' }}</div>
                <div v-if="core.aldisDevice(selectedDevice)?.message" class="status-message">{{ core.aldisDevice(selectedDevice)?.message }}</div>
                <div class="inspector-section"><h3>Latest operation</h3><template v-if="selectedDevice.last_operation"><p>{{ dateTime(selectedDevice.last_operation.completed_at || selectedDevice.last_operation.started_at) }}</p><span :class="selectedDevice.last_operation.status === 'ok' ? 'good' : 'warning-text'">{{ selectedDevice.last_operation.status }}</span></template><p v-else class="muted">No recorded operation</p><v-btn text small color="primary" class="flush-button" @click="deviceHistory(selectedDevice.id)"><v-icon left small>{{ icons.history }}</v-icon>Open device history</v-btn></div>
                <div class="inspector-shortcuts"><v-btn text small @click="openSettings(selectedDevice)"><v-icon small>{{ icons.settings }}</v-icon>Settings</v-btn><v-btn text small @click="showConnection = true"><v-icon small>{{ icons.link }}</v-icon>Connection</v-btn><v-btn text small @click="openLog(selectedDevice)"><v-icon small>{{ icons.log }}</v-icon>Logs</v-btn></div>
                <details class="inspector-section device-tools"><summary>Device actions</summary><v-btn small text :disabled="blocked || busy || !selectedDevice.actions?.can_verify" @click="core.runDeviceAction('verify', selectedDevice)">Verify connection</v-btn><v-btn small text :disabled="blocked || busy || !selectedDevice.actions?.can_build" @click="core.runDeviceAction('build', selectedDevice)">Build</v-btn><v-btn small text color="warning" :disabled="blocked || busy || !core.canFlashDevice(selectedDevice)" @click="core.flashDevice(selectedDevice)">Review flash</v-btn></details>
              </div>
              <div v-else class="inspector-section"><h3>Saved firmware images</h3><v-select :value="core.selectedArtifactRef(selectedDevice)" :items="core.artifactHistoryOptions(selectedDevice)" item-text="text" item-value="value" label="Firmware image" outlined dense hide-details @change="core.setSelectedArtifactRef(selectedDevice, $event)" /><p v-if="!selectedDevice.artifact_history?.length" class="muted mt-3">No retained image is available for this device.</p><v-btn outlined color="primary" class="mt-4" :disabled="blocked || busy || !selectedDevice.confirmed_by_user || !core.selectedArtifactRef(selectedDevice)" @click="core.flashSelectedArtifact(selectedDevice)"><v-icon small left>{{ icons.rollback }}</v-icon>Review rollback</v-btn>
                <template v-if="core.isCartographer(selectedDevice)"><h3 class="mt-6">Cartographer firmware</h3><v-select :value="core.selectedCartographerFirmwareKeys[selectedDevice.id]" :items="core.cartographerVersionOptions(selectedDevice)" item-text="label" item-value="value" outlined dense label="Version" @change="core.setCartographerFirmwareKey(selectedDevice, $event)" /><v-btn outlined small color="primary" :disabled="blocked || busy || !core.canFlashDevice(selectedDevice)" @click="core.flashDevice(selectedDevice)">Review update</v-btn></template>
              </div>
            </aside>
          </section>

          <host-versions v-if="view === 'klipper' && core" :engine="core" />

          <section v-if="view === 'history'" class="history-view">
            <div class="history-toolbar"><v-select v-model="historyDevice" :items="deviceFilters" label="Device" outlined dense hide-details /><v-select v-model="historyResult" :items="[{ text: 'All results', value: '' }, { text: 'Successful', value: 'ok' }, { text: 'Failed / interrupted', value: 'failed' }]" label="Result" outlined dense hide-details /><v-text-field v-model="historySearch" label="Search history" :prepend-inner-icon="icons.search" outlined dense hide-details clearable /></div>
            <v-alert v-if="historyError" dense text type="warning">{{ historyError }}</v-alert>
            <div class="split-view"><div class="timeline">
              <div v-if="!filteredEvents.length" class="empty-state"><v-icon size="36">{{ icons.history }}</v-icon><h2>{{ historyLoading ? 'Loading history' : 'No recorded events' }}</h2><p>{{ historyScope || 'History starts when an operation is recorded or observed.' }}</p></div>
              <template v-for="(event, index) in filteredEvents"><h3 v-if="index === 0 || day(eventTime(event)) !== day(eventTime(filteredEvents[index - 1]))" :key="event.id + '-day'" class="timeline-day">{{ day(eventTime(event)) }}</h3>
                <button :key="event.id" class="timeline-event" :class="{ selected: selectedEvent?.id === event.id }" @click="selectedEventId = event.id"><time>{{ time(eventTime(event)) }}</time><span class="timeline-node"><v-icon size="19" :color="event.status === 'ok' ? 'success' : 'warning'">{{ event.status === 'ok' ? icons.check : icons.warning }}</v-icon></span><div class="event-content"><strong>{{ eventTitle(event) }}</strong><span>{{ event.source === 'aldis' ? 'Aldis' : 'MCU Manager' }} · {{ event.status }}</span><div v-if="event.devices?.length" class="event-devices"><div v-for="device in event.devices" :key="device.name"><b>{{ device.name }}</b><span>{{ transition(device.before_version, device.target_version) }}</span></div></div><small v-else-if="event.before_version || event.target_ref">{{ transition(event.before_version, event.target_ref) }}</small><small v-if="event.error" class="warning-text">{{ event.error }}</small></div><v-icon small>{{ icons.chevron }}</v-icon></button>
              </template><p v-if="filteredEvents.length" class="history-scope muted">{{ historyScope }}</p>
            </div>
            <aside v-if="selectedEvent" class="inspector history-inspector"><h2>{{ eventTitle(selectedEvent) }}</h2><p>{{ dateTime(eventTime(selectedEvent)) }}</p><dl class="details"><dt>Source</dt><dd>{{ selectedEvent.source }}</dd><dt>Result</dt><dd :class="selectedEvent.status === 'ok' ? 'good' : 'warning-text'">{{ selectedEvent.status }}</dd><dt>Before</dt><dd>{{ selectedEvent.before_version || 'Not recorded' }}</dd><dt>Target / ref</dt><dd>{{ selectedEvent.target_ref || 'See device results' }}</dd><dt>Completed</dt><dd>{{ selectedEvent.completed_at ? dateTime(selectedEvent.completed_at) : 'Time not recorded' }}</dd><dt v-if="selectedEvent.profile_id">Profile</dt><dd v-if="selectedEvent.profile_id">{{ selectedEvent.profile_id }}</dd></dl>
              <div v-if="selectedEvent.devices?.length" class="inspector-section"><h3>Device results</h3><div v-for="device in selectedEvent.devices" :key="device.name" class="event-device-result"><strong>{{ device.name }}</strong><span>{{ transition(device.before_version, device.target_version) }}</span><small>{{ device.status }} {{ device.message }}</small></div></div>
              <v-btn v-if="eventDevice(selectedEvent)" outlined color="primary" class="mt-5" @click="openVersions(eventDevice(selectedEvent))"><v-icon small left>{{ icons.rollback }}</v-icon>Review available versions</v-btn>
              <v-btn v-if="selectedEvent.messages?.length" text small color="primary" class="mt-3" @click="historyLog(selectedEvent)"><v-icon small left>{{ icons.log }}</v-icon>View recorded output</v-btn>
            </aside></div>
          </section>

          <section v-if="view === 'profiles'" class="profiles-view"><div class="profile-toolbar"><v-select v-model="profileVendor" :items="vendorFilters" label="Manufacturer" outlined dense hide-details /><v-text-field v-model="profileSearch" label="Search hardware" :prepend-inner-icon="icons.search" outlined dense hide-details clearable /><v-checkbox v-model="includeReferences" hide-details label="Include reference-only records" /></div><div class="profile-layout"><div class="profile-list"><button v-for="profile in filteredProfiles" :key="profile.id" :class="{ selected: selectedProfileId === profile.id }" @click="selectedProfileId = profile.id"><v-icon small>{{ icons.chip }}</v-icon><div><strong>{{ profile.name }}</strong><span>{{ profile.vendor }} · {{ profile.settings?.klipper?.processor || (profile.vendor === 'Cartographer' ? 'Vendor firmware' : 'Reference only') }}</span></div><span class="profile-mode">{{ modeLabel(profile.settings?.klipper?.communication) }}</span></button><div v-if="!filteredProfiles.length" class="empty-state">No matching profiles</div></div><aside v-if="catalogSelection && core" class="inspector"><h2>{{ catalogSelection.name }}</h2><p>{{ catalogSelection.vendor }}</p><div class="hardware-status" :class="{ good: catalogSelection.verification?.ready }"><v-icon :color="catalogSelection.verification?.ready ? 'success' : 'warning'">{{ catalogSelection.verification?.ready ? icons.check : icons.warning }}</v-icon>{{ catalogSelection.verification?.ready ? 'Build settings available' : 'Local build settings incomplete' }}</div><h3 class="mt-5">Klipper / Kalico</h3><dl class="details"><template v-for="row in core.profileSettingsRows(catalogSelection.settings?.klipper)"><dt :key="row.label">{{ row.label }}</dt><dd :key="row.label + '-value'">{{ row.value }}</dd></template></dl><div class="inspector-section"><h3>Board documentation</h3><a v-for="url in safeSources(catalogSelection)" :key="url" :href="url" target="_blank" rel="noopener noreferrer" class="source-link">{{ sourceTitle(url) }}<v-icon small>{{ icons.external }}</v-icon></a></div><v-btn small outlined color="primary" :disabled="blocked || busy || !catalogSelection.custom_template" @click="core.openCustomProfile(catalogSelection.id, false)">Customize profile</v-btn><v-btn small text class="mt-3" :href="issueLink(catalogSelection)" target="_blank" rel="noopener noreferrer"><v-icon small left>{{ icons.flag }}</v-icon>Report profile issue</v-btn></aside></div></section>

          <section v-if="view === 'settings'" class="settings-view"><h2>Connection and safety</h2><dl class="settings-details"><dt>Moonraker</dt><dd>{{ state.connected ? 'Connected' : 'Disconnected' }}</dd><dt>Backend protocol</dt><dd>{{ state.protocol || 'Unavailable' }}</dd><dt>Operation worker</dt><dd>{{ state.worker ? 'Ready' : 'Not ready' }}</dd><dt>Aldis</dt><dd>{{ core && !core.aldisBlocker ? 'Available' : (core && core.aldisMessage) || 'Not available' }}</dd><dt>Printer state</dt><dd>{{ state.printState }}</dd><dt>Firmware operations</dt><dd>{{ blocked ? 'Blocked' : 'Available while idle' }}</dd><dt>Application</dt><dd>{{ appVersion }}</dd></dl><v-divider class="my-6" /><h2>Appearance</h2><v-switch :input-value="$vuetify.theme.dark" label="Dark theme" hide-details @change="setTheme" /><v-divider class="my-6" /><h2>Session</h2><v-btn small outlined :disabled="connection.demo" @click="connection.logout()"><v-icon small left>{{ icons.logout }}</v-icon>Sign out</v-btn></section>

          <section v-if="core && (activityText || busy)" class="activity-strip"><button class="activity-heading" @click="activityExpanded = !activityExpanded"><span> {{ busy ? 'Operation in progress' : 'Last operation' }} <v-icon v-if="!busy" small :color="activityFailed ? 'warning' : 'success'">{{ activityFailed ? icons.warning : icons.check }}</v-icon><small>{{ busy ? 'Running' : activityFailed ? 'Needs attention' : 'Completed' }}</small></span><v-icon small>{{ activityExpanded ? icons.down : icons.chevron }}</v-icon></button><v-progress-linear v-if="busy" indeterminate height="2" /><pre v-show="activityExpanded" ref="activityOutput">{{ activityText || 'Waiting for output…' }}</pre><div class="activity-footer">{{ busy ? 'Do not disconnect a device while programming.' : 'No operation running' }}</div></section>
        </main>
      </div>
    </div>

    <mcu-engine v-if="state.connected && !state.needsLogin" ref="engine" workspace @hook:mounted="captureEngine" @hook:beforeDestroy="core = null" />

    <v-dialog v-model="showSettings" max-width="760" scrollable>
      <v-card v-if="selectedDevice && core">
        <v-card-title><v-icon left>{{ icons.chip }}</v-icon>{{ selectedDevice.id }} · Hardware settings<v-spacer /><v-btn icon aria-label="Close hardware settings" @click="showSettings = false"><v-icon>{{ icons.close }}</v-icon></v-btn></v-card-title>
        <v-card-text>
          <v-select :value="core.selectedHardwareProfile(selectedDevice)" :items="core.hardwareProfileOptions(selectedDevice)" item-text="label" item-value="value" label="Hardware profile" outlined dense :disabled="busy || blocked" @change="chooseProfile" />
          <v-alert v-if="core.isCartographer(selectedDevice)" dense text type="info">Cartographer uses vendor firmware, not a Klipper / Kalico build. Verify the probe model and its {{ selectedDevice.transport === 'can' ? 'CAN' : 'USB' }} connection.</v-alert>
          <template v-else>
            <v-alert v-if="selectedProfile?.verification?.ready === false" dense text type="warning"><div v-for="reason in selectedProfile.verification.reasons" :key="reason">{{ reason }}</div></v-alert>
            <template v-for="section in settingsSections"><h3 :key="section">{{ section === 'klipper' ? 'Klipper / Kalico' : 'Katapult' }}</h3><dl :key="section + '-rows'" class="details"><template v-for="row in core.profileSettingsRows(selectedProfile?.settings?.[section])"><dt :key="row.label">{{ row.label }}</dt><dd :key="row.label + '-value'">{{ row.value }}</dd></template></dl></template>
          </template>
          <v-checkbox v-model="hardwareChecked" :label="core.isCartographer(selectedDevice) ? 'I checked the Cartographer model and USB / CAN connection.' : 'I checked the board revision, MCU, pins and offsets against the hardware.'" :disabled="blocked || busy" />
        </v-card-text>
        <v-card-actions><v-btn v-if="!core.isCartographer(selectedDevice)" text color="primary" :disabled="blocked || busy || !selectedProfile?.custom_template" @click="core.openCustomProfile(core.selectedHardwareProfile(selectedDevice), false, selectedDevice.id)">Customize</v-btn><v-spacer /><v-btn text @click="showSettings = false">Cancel</v-btn><v-btn color="primary" :disabled="blocked || busy || !hardwareChecked || !core.canConfirmHardwareProfile(selectedDevice)" @click="confirmHardware">Confirm hardware</v-btn></v-card-actions>
      </v-card>
    </v-dialog>
    <v-dialog v-model="showConnection" max-width="650"><v-card v-if="selectedDevice"><v-card-title>MCU connection</v-card-title><v-card-text><pre class="connection-snippet">{{ selectedDevice.printer_cfg_snippet || connectionSnippet(selectedDevice) }}</pre></v-card-text><v-card-actions><v-btn text color="primary" @click="copyConnection">Copy</v-btn><v-spacer /><v-btn text @click="showConnection = false">Close</v-btn></v-card-actions></v-card></v-dialog>
    <v-dialog v-model="showLog" max-width="1000" scrollable><v-card><v-card-title>{{ logTitle }}<v-spacer /><v-btn icon aria-label="Close log" @click="showLog = false"><v-icon>{{ icons.close }}</v-icon></v-btn></v-card-title><v-card-text><pre class="log-output">{{ logText }}</pre></v-card-text></v-card></v-dialog>
    <v-dialog :value="state.needsLogin" persistent max-width="420"><v-card><v-card-title>Sign in to Moonraker</v-card-title><v-card-text><v-form @submit.prevent="signIn"><v-text-field v-model="username" label="Username" autocomplete="username" outlined dense /><v-text-field v-model="password" label="Password" type="password" autocomplete="current-password" outlined dense /><v-alert v-if="loginError" dense text type="error">{{ loginError }}</v-alert><v-btn type="submit" block color="primary" :loading="loggingIn" :disabled="!username || !password">Sign in</v-btn></v-form></v-card-text></v-card></v-dialog>
    <v-snackbar :value="!!state.notice" :timeout="5000" :color="state.noticeKind === 'success' ? 'success' : 'info'" @input="state.notice = ''">{{ state.notice }}<template #action><v-btn icon aria-label="Dismiss notification" @click="state.notice = ''"><v-icon>{{ icons.close }}</v-icon></v-btn></template></v-snackbar>
  </v-app>
</template>

<script lang="ts">
import { Component, Vue, Watch } from 'vue-property-decorator'
import McuEngine from './generated/McuUpdateManagerPanel.vue'
import HostVersions from './HostVersions.vue'
import { version } from '../package.json'
import { connection } from './connection'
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
type View = 'devices' | 'klipper' | 'history' | 'profiles' | 'settings'

@Component({ components: { McuEngine, HostVersions } })
export default class App extends Vue {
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
  view: View = 'devices'
  core: Engine | null = null
  mobileNav = false
  settingsSections: Array<'klipper' | 'katapult'> = ['klipper', 'katapult']
  selectedDeviceId = ''
  detailOpen = false
  detailTab = 0
  showSettings = false
  showConnection = false
  showLog = false
  hardwareChecked = false
  logTitle = 'Operation log'
  logText = ''
  activityExpanded = true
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

  get ready(): boolean { return this.state.protocol === 2 && this.state.worker }
  get blocked(): boolean { return connection.blocked || !this.ready }
  get busy(): boolean { return !!(this.core?.busy || this.core?.aldisRunning) }
  get pageTitle(): string { return this.navigation.find(item => item.id === this.view)?.label || 'Devices' }
  get printerUrl(): string { return (connection.prefix || '') + '/' }
  get devices(): Device[] { return this.core?.devices || [] }
  get selectedDevice(): Device | undefined { return this.devices.find(device => device.id === this.selectedDeviceId) || this.devices[0] }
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
  get activityText(): string { return this.core?.operationDialogText || this.devices.find(device => device.last_operation?.log_tail)?.last_operation?.log_tail || '' }
  get activityFailed(): boolean { return !!this.core?.operationDialogError || this.devices.some(device => device.last_operation?.status === 'failed') }

  mounted() {
    this.readRoute()
    window.addEventListener('hashchange', this.readRoute)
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
  beforeDestroy() { window.removeEventListener('hashchange', this.readRoute); if (this.refreshTimer) clearInterval(this.refreshTimer); if (this.agentRefresh) clearTimeout(this.agentRefresh); this.disposeEvents?.(); connection.stop() }
  readRoute() { const view = location.hash.slice(1); if (this.navigation.some(item => item.id === view)) this.view = view as View }
  navigate(view: string) { if (!this.navigation.some(item => item.id === view)) return; this.view = view as View; location.hash = view; this.mobileNav = false; if (view === 'history') void this.loadHistory() }
  captureEngine() { this.core = this.$refs.engine as Engine; if (this.view === 'history') void this.loadHistory() }
  async scan() { await this.core?.refresh(true) }
  selectDevice(id: string) { this.selectedDeviceId = id; this.detailOpen = true; this.hardwareChecked = false }
  connectionLabel(device: Device): string { return `${(device.transport || 'unknown').toUpperCase()}${device.can_interface ? ` · ${device.can_interface}` : ''}` }
  modeLabel(value: unknown): string { const labels: Record<string, string> = { usb: 'USB', canbus: 'CAN', usb_to_canbus_bridge: 'USB-CAN bridge' }; return typeof value === 'string' ? labels[value] || value : '' }
  isUpdate(device: Device): boolean { return !!this.core && (this.core.aldisCanUpdate(device) || this.core.canUpdateLegacy(device)) }
  updateDevice(device: Device) { if (this.blocked || this.busy) return; if (this.core?.aldisCanUpdate(device)) void this.core.updateWithAldis(device); else void this.core?.updateLegacy(device) }
  openSettings(device: Device) {
    this.selectDevice(device.id)
    const options = this.core?.hardwareProfileOptions(device) || []
    if (!this.core?.selectedHardwareProfile(device) && options.length === 1) this.core?.setSelectedHardwareProfile(device, options[0].value)
    this.hardwareChecked = false
    this.showSettings = true
  }
  chooseProfile(id: string) { if (this.selectedDevice) this.core?.setSelectedHardwareProfile(this.selectedDevice, id); this.hardwareChecked = false }
  async confirmHardware() {
    if (this.blocked || this.busy || !this.hardwareChecked || !this.selectedDevice || !this.core?.canConfirmHardwareProfile(this.selectedDevice)) return
    await this.core.confirmDevice(this.selectedDevice)
    if (!this.core.errorMessage) this.showSettings = false
  }
  connectionSnippet(device: Device): string { return device.transport === 'can' ? `[mcu ${device.id === 'mcu' ? '' : device.id}]\ncanbus_uuid: ${device.canbus_uuid || ''}\ncanbus_interface: ${device.can_interface || 'can0'}`.replace('[mcu ]', '[mcu]') : `[mcu ${device.id}]\nserial: ${device.serial || ''}` }
  async copyConnection() { if (!this.selectedDevice) return; try { await navigator.clipboard.writeText(this.selectedDevice.printer_cfg_snippet || this.connectionSnippet(this.selectedDevice)); this.state.notice = 'Connection block copied.' } catch { this.state.notice = 'Clipboard unavailable; select and copy the connection block.' } }
  async openLog(device: Device) { this.showLog = true; this.logTitle = `${device.id} · Operation log`; this.logText = 'Loading…'; try { const log = await connection.json<{ content: string }>(`/machine/mcu-update-manager/log?device_id=${encodeURIComponent(device.id)}`); this.logText = log.content } catch (error) { this.logText = error instanceof Error ? error.message : 'Log unavailable' } }
  async loadHistory() { if (this.historyLoading || !this.state.connected) return; this.historyLoading = true; try { const result = await connection.json<{ events: HistoryEvent[]; scope: string; warning?: string }>('/machine/mcu-update-manager/history'); if (!Array.isArray(result.events)) throw new Error('Invalid history response'); this.events = result.events; this.historyScope = result.scope; this.historyError = result.warning || '' } catch (error) { this.historyError = error instanceof Error ? error.message : 'History unavailable' } finally { this.historyLoading = false } }
  eventTime(event: HistoryEvent): string { return event.completed_at || event.started_at || '' }
  dateTime(value?: string): string { return value && Number.isFinite(Date.parse(value)) ? new Date(value).toLocaleString() : 'Time not recorded' }
  day(value: string): string { return value && Number.isFinite(Date.parse(value)) ? new Date(value).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : 'Time not recorded' }
  time(value: string): string { return value && Number.isFinite(Date.parse(value)) ? new Date(value).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' }) : '—' }
  transition(before?: string, after?: string): string { return before || after ? `${before || 'Not recorded'} → ${after || 'Not recorded'}` : 'Versions not recorded' }
  eventTitle(event: HistoryEvent): string { if (event.action === 'update_all') return `Update All · ${event.devices?.length || 0} MCUs`; if (event.action === 'switch_firmware_ref') return 'Host source changed'; const labels: Record<string, string> = { flash: 'Firmware flash', build: 'Firmware build', legacy_update: 'Legacy firmware update', dfu_flash: 'DFU / bootloader flash', update: 'Firmware update', verify: 'Connection check' }; return `${event.device_id ? event.device_id + ' · ' : ''}${labels[event.action] || event.action}` }
  eventDevice(event: HistoryEvent): string { const name = event.device_id || event.devices?.[0]?.name || ''; return this.devices.find(device => device.id === name || `mcu ${device.id}` === name)?.id || '' }
  deviceHistory(id: string) { this.historyDevice = id; this.navigate('history') }
  openVersions(id: string) { this.selectDevice(id); this.detailTab = 1; this.navigate('devices') }
  historyLog(event: HistoryEvent) { this.logTitle = this.eventTitle(event); this.logText = (event.messages || []).map(item => `${item.device ? item.device + ': ' : ''}${item.message}`).join('\n'); this.showLog = true }
  exportHistory() { const url = URL.createObjectURL(new Blob([JSON.stringify({ scope: this.historyScope, events: this.filteredEvents }, null, 2)], { type: 'application/json' })); const link = document.createElement('a'); link.href = url; link.download = 'mcu-operation-history.json'; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000) }
  safeSources(profile: Profile): string[] { return (profile.settings?.sources || []).filter(value => { try { const url = new URL(value); return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password } catch { return false } }) }
  sourceTitle(value: string): string { try { return new URL(value).hostname + decodeURIComponent(new URL(value).pathname) } catch { return value } }
  issueLink(profile: Profile): string { const body = `## Hardware\nProfile: ${profile.id}\nBoard: ${profile.name}\nProcessor: ${profile.settings?.klipper?.processor || 'Please specify'}\n\n## Official documentation\n${this.safeSources(profile).join('\n')}\n\n## Problem / proposed correction\n\n## Flashing instructions for this exact revision\n1. Enter DFU/BOOTSEL/Katapult:\n2. Initial firmware / bootloader:\n3. Remove BOOT jumper and reconnect:\n4. Install application and verify:\n\n## Evidence\nAttach the relevant .config files or menuconfig screenshots. Review all attachments for private data.\n`; return `https://github.com/locki-cz/mcu-update-manager/issues/new?title=${encodeURIComponent('Profile: ' + (profile.name || profile.id))}&body=${encodeURIComponent(body)}` }
  setTheme(dark: boolean) { this.$vuetify.theme.dark = dark; try { localStorage.setItem('mcu-manager-theme', dark ? 'dark' : 'light') } catch { /* Theme remains in memory. */ } }
  async signIn() { this.loggingIn = true; this.loginError = ''; try { await connection.login(this.username, this.password) } catch (error) { this.loginError = error instanceof Error ? error.message : 'Sign-in failed' } finally { this.password = ''; this.loggingIn = false } }
  @Watch('activityText') onActivityChanged() { this.$nextTick(() => { const output = this.$refs.activityOutput as HTMLElement | undefined; if (output) output.scrollTop = output.scrollHeight }) }
  @Watch('view') onViewChanged() { if (this.view === 'history') void this.loadHistory() }
}
</script>
