import type { FirmwareVersionOption, McuUpdateManagerArtifact, McuUpdateManagerProfileMatch, McuUpdateManagerArtifactHistory, McuUpdateManagerOperation, McuUpdateManagerDevice, McuUpdateManagerStatus, CustomProfileFields, CustomProcessorOptions, McuUpdateManagerCachedJob, McuUpdateManagerOperationStatus } from '../types/firmware'
import { Component, Mixins, Watch } from 'vue-property-decorator'
import FirmwareTransport from './FirmwareTransport'
import WizardState from '../stores/WizardState'
import OperationState from '../stores/OperationState'
import ReviewState from '../stores/ReviewState'
import DeviceState from '../stores/DeviceState'
import { verifiedKatapultResult } from './setup-resume'

import { isRecord } from '../utils/firmware'
import {
    mdiCheck,
    mdiCloseThick,
    mdiProgressUpload,
    mdiProgressQuestion,
    mdiAlertCircleOutline,
    mdiCheckCircle,
    mdiCheckboxBlankCircleOutline,
    mdiChevronDown,
    mdiChevronUp,
    mdiChip,
    mdiContentCopy,
    mdiFileDocumentOutline,
    mdiDownload,
    mdiFlash,
    mdiHammerWrench,
    mdiHistory,
    mdiProgressClock,
    mdiPlus,
    mdiPencil,
    mdiRadar,
    mdiShieldCheck,
    mdiSourceBranch,
    mdiSwapHorizontal,
    mdiUsb,
} from '@mdi/js'

class McuUpdateManagerApiError extends Error {
    constructor(
        message: string,
        readonly status: number
    ) {
        super(message)
    }
}

function emptyCustomProfile(): CustomProfileFields {
    return {
        name: '', vendor: '', family: 'toolhead', chip: '', transport: 'can', architecture: 'stm32',
        processor: '', clock_reference: '8MHz crystal', bootloader_offset: '8KiB', communication: 'canbus',
        can_rx_pin: '', can_tx_pin: '', usb_pins: 'PA11/PA12', flash_method: 'can_katapult',
        use_katapult: true, application_start_offset: '8KiB', bootloader_communication: 'canbus',
        bootloader_clock_reference: '8MHz crystal', bootloader_can_rx_pin: '', bootloader_can_tx_pin: '',
        bootloader_usb_pins: 'PA11/PA12', initial_flash_method: 'dfu_util', dfu_vid_pid: '0483:df11',
    }
}

@Component
export default class FirmwareController extends Mixins(FirmwareTransport, DeviceState, WizardState, OperationState, ReviewState) {
    mdiCheck = mdiCheck
    mdiCloseThick = mdiCloseThick
    mdiProgressUpload = mdiProgressUpload
    mdiProgressQuestion = mdiProgressQuestion
    mdiAlertCircleOutline = mdiAlertCircleOutline
    mdiCheckCircle = mdiCheckCircle
    mdiCheckboxBlankCircleOutline = mdiCheckboxBlankCircleOutline
    mdiChevronDown = mdiChevronDown
    mdiChevronUp = mdiChevronUp
    mdiChip = mdiChip
    mdiContentCopy = mdiContentCopy
    mdiFileDocumentOutline = mdiFileDocumentOutline
    mdiDownload = mdiDownload
    mdiFlash = mdiFlash
    mdiHammerWrench = mdiHammerWrench
    mdiHistory = mdiHistory
    mdiProgressClock = mdiProgressClock
    mdiPlus = mdiPlus
    mdiPencil = mdiPencil
    mdiRadar = mdiRadar
    mdiShieldCheck = mdiShieldCheck
    mdiSourceBranch = mdiSourceBranch
    mdiSwapHorizontal = mdiSwapHorizontal
    mdiUsb = mdiUsb

    busy = false
    legacyUpdatePhase = ''
    bulkReviewOpen = false
    updateReviewOpen = false
    singleUpdateConfirmed = false
    singleUpdateDeviceId = ''
    singleUpdateDeviceName = ''
    singleUpdateProfileId = ''
    singleUpdateProfileName = ''
    singleUpdateSettings: Array<{ label: string; value: string }> = []
    singleUpdateTarget = ''
    singleUpdatePlanToken = ''
    singleUpdateSourceCommit = ''
    singleUpdateKind: 'legacy' | 'aldis' | 'downgrade' = 'legacy'
    updateAllConfirmed = false
    pendingUpdateNames: string[] = []
    aldisHostVersion = ''
    busyAction = ''
    errorMessage = ''
    loaded = false
    loading = false
    scanning = false
    progressRefreshTimer: number | null = null
    operationRefreshPromise: Promise<void> | null = null
    refreshPromise: Promise<void> | null = null
    selectedFirmwareRef = 'current'
    profileEditorOpen = false
    aldisMessage = ''
    aldisMcus: Array<{ name: string; state: string; message?: string; actions?: string[] }> = []
    aldisRunning = false
    aldisBlocker = ''
    aldisTimer: number | null = null
    customProfileSaving = false
    customProfileError = ''
    customHardwareOptionsError = ''
    customHardwareOptionsLoading = false
    customProfileTemplateId = ''
    editingCustomProfileId = ''
    customProfileDeviceId = ''
    customProfileFields: CustomProfileFields = emptyCustomProfile()
    customHardwareOptions: Record<string, CustomProcessorOptions> = {}
    customProfileTemplateRequestId = 0
    scanPhaseIndex = 0
    scanPhaseTimer: number | null = null

    get wizardUsbCandidates(): string[] {
        return (this.status?.serial_devices ?? []).map(item => item.name || '').filter(name => /^usb-katapult_[a-z0-9_-]+$/i.test(name))
    }

    async flashUsbApplication() {
        const serial = this.wizardUsbSerial
        const profile = this.wizardProfile
        if (!this.wizardConfirmed || !this.wizardScanned || !profile?.verification?.ready || !this.wizardUsbCandidates.includes(serial) || this.busy || this.loading || this.printerIsPrinting) return
        const settings = profile.settings?.klipper
        const summary = this.profileSettingsRows(settings).map(row => row.label + ': ' + row.value).join('\n')
        if (!await this.confirmAction('Flash ' + profile.name + ' via USB Katapult?\n' + serial + '\n\n' + summary)) return
        if (profile.id !== this.wizardProfileId || serial !== this.wizardUsbSerial || !this.wizardUsbCandidates.includes(serial) || this.busy || this.printerIsPrinting) return
        this.cancelSetup()
        await this.runRequest('dfu_flash', { id: serial }, { profile_id: profile.id, firmware_kind: 'klipper', communication: settings?.communication, usb_bootloader: serial })
    }

    get wizardVendors(): string[] {
        return [...new Set((this.status?.profile_catalog ?? []).filter((profile) => (profile.supports_dfu || profile.initial_flash?.physical_steps?.length) && profile.vendor).map((profile) => profile.vendor as string))].sort()
    }

    get wizardProfileOptions(): Array<{ label: string; value: string }> {
        return (this.status?.profile_catalog ?? []).filter((profile) => (profile.supports_dfu || profile.initial_flash?.physical_steps?.length) && profile.vendor === this.wizardVendor)
            .map((profile) => ({ label: this.hardwareProfileLabel(profile), value: profile.id }))
    }

    get wizardProfile() {
        return this.status?.profile_catalog?.find((profile) => profile.id === this.wizardProfileId)
    }

    get wizardProcessor(): string {
        const processor = this.wizardProfile?.settings?.klipper?.processor
        return typeof processor === 'string' ? processor.trim() : ''
    }

    get wizardSourceUrl(): string {
        const url = this.wizardProfile?.settings?.sources?.[0] || ''
        return /^https?:\/\//i.test(url) ? url : ''
    }

    get wizardDfuDevices(): Array<{ label: string; value: string }> {
        const expected = (this.wizardProfile?.initial_flash?.dfu_vid_pid || this.wizardProfile?.initial_flash?.boot_vid_pid)?.toLowerCase()
        if (!expected) return []
        return this.devices.filter((device) => this.isDfuDevice(device) && device.usb_device?.vid_pid?.toLowerCase() === expected)
            .map((device) => ({ label: device.display_id || device.id, value: device.id }))
    }

    get wizardTargets(): Array<{ label: string; value: string }> {
        return (this.wizardProfile?.targets ?? []).map((target) => ({ label: target.label, value: `${target.kind}:${target.communication}` }))
    }

    get wizardKatapultSettings(): Record<string, string | number | boolean> {
        return this.wizardSelectedTarget?.settings || { ...this.wizardProfile?.settings?.katapult, communication: this.wizardTarget.split(':')[1] || '' }
    }

    get wizardReconnectSteps(): string[] {
        if (!this.wizardTarget.startsWith('katapult:')) return []
        const transport = this.wizardTarget.split(':')[1]
        const steps = this.wizardProfile?.initial_flash?.after_katapult_steps
        if (steps?.length && transport === this.wizardProfile?.settings?.katapult?.communication) return steps
        return [
            'Disconnect USB and switch off separate board power before changing jumpers or cables.',
            'If you fitted a BOOT or BOOT0 jumper to enter DFU, remove it. If you used a BOOT or BOOTSEL button instead, release it.',
            'Set power and interface selection jumpers according to the guide for your board revision.',
            transport === 'usb' ? 'Reconnect USB, restore the required power and scan for USB Katapult.'
                : transport === 'canbus' ? 'Connect CAN, restore the required power and scan for CAN Katapult.'
                    : 'Reconnect the selected bootloader interface according to the board guide and restore power.',
        ]
    }

    get wizardSelectedTarget() {
        return this.wizardProfile?.targets?.find((target) => `${target.kind}:${target.communication}` === this.wizardTarget)
    }

    get wizardKlipperSettings(): Record<string, string | number | boolean> | undefined {
        return this.wizardSelectedTarget?.kind === 'klipper' ? this.wizardSelectedTarget.settings : this.wizardProfile?.settings?.klipper
    }

    get wizardKatapultNodes(): string[] {
        return (this.status?.can_nodes ?? []).filter((node) => ['katapult', 'canboot'].includes((node.application || '').toLowerCase()) && !!node.uuid)
            .map((node) => node.uuid as string)
    }

    get detectedDfuCount(): number {
        return this.devices.filter((device) => this.isDfuDevice(device) && device.usb_device?.vid_pid?.toLowerCase() !== '2e8a:0003').length
    }

    get detectedBootselCount(): number {
        return this.devices.filter((device) => this.isDfuDevice(device) && device.usb_device?.vid_pid?.toLowerCase() === '2e8a:0003').length
    }

    get wizardCanFlash(): boolean {
        return !!this.wizardProfile?.supports_dfu && this.wizardProfile.verification?.ready === true && !!this.wizardProcessor && this.wizardConfirmed &&
            this.wizardDfuDevices.some((device) => device.value === this.wizardDeviceId) &&
            this.wizardTargets.some((target) => target.value === this.wizardTarget) &&
            !this.busy && !this.loading && !this.printerIsPrinting
    }

    get wizardCanContinue(): boolean {
        if (this.wizardStage === 0) return !!this.wizardProfile && !!this.wizardProcessor
        if (this.wizardStage === 1) return this.wizardApplicationMode ? this.wizardUsbSupported : !!this.wizardSelectedTarget && this.wizardProfile?.verification?.ready === true && !!this.wizardProfile?.supports_dfu
        if (this.wizardStage === 2) return this.wizardApplicationMode ? this.wizardScanned && this.wizardUsbCandidates.includes(this.wizardUsbSerial) : !this.wizardKatapultFlashed && this.wizardScanned && this.wizardDfuDevices.some(item => item.value === this.wizardDeviceId)
        return false
    }

    get wizardUsbSupported(): boolean {
        return this.wizardProfile?.verification?.ready === true && this.wizardProfile.settings?.katapult?.communication === 'usb' && this.wizardProfile.settings?.klipper?.architecture === 'stm32'
    }

    nextWizardStage() { if (this.wizardCanContinue) { this.wizardConfirmed = false; this.wizardStage = Math.min(3, this.wizardStage + 1) } }

    get wizardReviewSignature(): string { return JSON.stringify([this.wizardProfileId, this.wizardProfile?.settings, this.wizardTarget, this.wizardApplicationMode, this.wizardUsbSerial, this.wizardDeviceId]) }
    @Watch('wizardReviewSignature') invalidateWizardReview() { this.wizardConfirmed = false }

    get updateReviewSignature(): string { const device = this.devices.find(item => item.id === this.singleUpdateDeviceId); return JSON.stringify([this.aldisHostVersion, device?.confirmed_profile, device?.firmware_version, this.selectedCatalogProfile(device || { id: '' })?.settings, this.aldisUpdateCandidates.map(item => item.id)]) }
    @Watch('updateReviewSignature') invalidateUpdateReview() { this.singleUpdateConfirmed = false; this.updateAllConfirmed = false }

    @Watch('wizardProfileId')
    onWizardProfileChanged() {
        this.wizardStage = 0
        this.wizardKatapultFlashed = false
        this.wizardDeviceId = this.wizardDfuDevices.some((device) => device.value === this.wizardPreferredDeviceId) ? this.wizardPreferredDeviceId : ''
        this.wizardConfirmed = false
        this.selectSingleWizardOptions()
    }

    @Watch('wizardVendors')
    @Watch('wizardProfileOptions')
    @Watch('wizardTargets')
    @Watch('wizardDfuDevices')
    @Watch('wizardUsbCandidates')
    selectSingleWizardOptions() {
        if (!this.setupOpen) return
        const choose = (current: string, values: string[]) =>
            values.includes(current) ? current : values.length === 1 ? values[0] : ''
        this.wizardVendor = choose(this.wizardVendor, this.wizardVendors)
        this.wizardProfileId = choose(this.wizardProfileId, this.wizardProfileOptions.map(item => item.value))
        this.wizardTarget = choose(this.wizardTarget, this.wizardTargets.map(item => item.value))
        this.wizardDeviceId = choose(this.wizardDeviceId, this.wizardDfuDevices.map(item => item.value))
        this.wizardUsbSerial = choose(this.wizardUsbSerial, this.wizardUsbCandidates)
    }

    @Watch('wizardTarget')
    @Watch('wizardDeviceId')
    onWizardSelectionChanged() {
        this.wizardConfirmed = false
    }

    openSetup(deviceId = '') {
        this.wizardStage = 0
        this.wizardApplicationMode = false
        this.wizardUsbSerial = ''
        this.wizardKatapultJobId = ''
        this.wizardKatapultFlashed = false
        this.wizardVendor = ''
        this.wizardProfileId = ''
        this.wizardPreferredDeviceId = deviceId
        this.wizardDeviceId = deviceId
        this.wizardTarget = ''
        this.wizardConfirmed = false
        this.wizardScanned = !!deviceId
        this.setupOpen = true
        this.selectSingleWizardOptions()
    }

    cancelSetup() {
        this.wizardConfirmed = false
        this.wizardResumeJobId = ''
        this.setupOpen = false
        this.wizardKatapultJobId = ''
        this.wizardKatapultFlashed = false
    }

    async scanForWizard() {
        if (this.scanning || this.busy || this.printerIsPrinting) return
        this.wizardUsbSerial = ''
        this.wizardDeviceId = ''
        this.wizardPreferredDeviceId = ''
        this.wizardScanned = false
        await this.scanDevices()
        this.wizardScanned = !this.errorMessage
        this.selectSingleWizardOptions()
    }

    async scanDevices() {
        if (this.scanning || this.busy || this.printerIsPrinting) return
        this.scanning = true
        try {
            // A user scan must perform discovery even when a configured-only refresh is pending.
            if (this.refreshPromise) await this.refreshPromise
            await this.refresh(true)
        } finally {
            this.scanning = false
        }
    }

    async flashFromWizard() {
        if (!this.wizardCanFlash) return
        const device = this.devices.find((item) => item.id === this.wizardDeviceId)
        const profileId = this.wizardProfileId
        const target = this.wizardTarget.split(':')
        if (!device || target.length !== 2) return
        const confirmed = await this.confirmAction(`Flash ${this.wizardProfile?.name || profileId} (processor: ${this.wizardProcessor}, ${target[0]}, ${target[1]}) to ${device.display_id || device.id}?`, this.requestReview('/dfu_flash', { device_id: device.id, profile_id: profileId, firmware_kind: target[0], communication: target[1] }))
        if (!confirmed || !this.wizardCanFlash || this.wizardProfileId !== profileId || this.wizardTarget !== target.join(':')) return
        this.wizardKatapultJobId = ''
        this.wizardKatapultFlashed = false
        this.setupOpen = false
        await this.runRequest('dfu_flash', device, { profile_id: profileId, firmware_kind: target[0], communication: target[1] })
    }

    continueWizardAfterKatapult() {
        if (!this.wizardKatapultFlashed) return
        this.operationOpen = false
        this.wizardScanned = false
        this.wizardConfirmed = false
        this.wizardStage = 2
        this.wizardApplicationMode = this.wizardTarget === 'katapult:usb'
        this.setupOpen = true
    }

    async restoreWizardResume() {
        if (!this.wizardResumeJobId) return
        const jobId = this.wizardResumeJobId
        await this.refreshOperation()
        if (jobId !== this.wizardResumeJobId) return
        if (verifiedKatapultResult(this.latestJob, { jobId, profileId: this.wizardProfileId, target: this.wizardTarget })) {
            this.wizardKatapultJobId = jobId
            this.wizardKatapultFlashed = true
            this.wizardStage = 2
            this.wizardApplicationMode = this.wizardTarget === 'katapult:usb'
            this.wizardScanned = false
            this.wizardConfirmed = false
            this.wizardResumeNotice = 'Previous Katapult installation matched the backend job, board profile and target. Reconnect and run a fresh scan before continuing.'
        } else {
            this.wizardResumeNotice = 'The previous bootloader installation cannot be verified from the retained backend job. Inspect Activity; no completion or device identity was restored.'
        }
    }

    start() {
        void this.refresh()
    }

    beforeDestroy() {
        this.resolveConfirmation(false)
        this.stopProgressRefresh()
        this.stopScanProgress()
        if (this.aldisTimer !== null) window.clearTimeout(this.aldisTimer)
    }

    get devices(): McuUpdateManagerDevice[] {
        return this.status?.devices ?? []
    }

    async acknowledgeRecovery() {
        if (!await this.confirmAction('Confirm that you inspected and recovered the interrupted device. This cancels the old job; it does not retry flashing.')) return
        try {
            await this.fetchApi('/machine/mcu-update-manager/acknowledge_recovery', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ job_id: this.recoveryJobId, device_checked: true }),
            })
            this.operationRecoveryRequired = false
            await this.refreshOperation()
        } catch (error) {
            this.operationError = this.formatError(error)
        }
    }

    onOperationLogScroll(event: Event) {
        const log = event.target as HTMLElement
        this.operationLogFollow = log.scrollHeight - log.scrollTop - log.clientHeight < 32
    }

    openOperation(device: string, kind: string) {
        this.operationDevice = device
        this.operationKind = kind
        this.operationPhase = 'Preparing'
        this.operationError = ''
        this.operationWarning = ''
        this.operationBuildLog = ''
        this.operationFlashLog = ''
        this.operationJobId = ''
        this.operationLogFollow = true
        this.operationRunning = true
        this.operationOpen = true
    }

    get customProfileTemplates(): Array<{ label: string; value: string }> {
        return (this.status?.profile_catalog ?? []).filter((profile) => profile.custom_template).map((profile) => ({
            label: `${profile.custom ? 'Custom | ' : ''}${profile.name ?? profile.id}${profile.supports_klipper ? '' : ' (needs hardware settings)'}`,
            value: profile.id,
        }))
    }

    get customProcessorOptions(): string[] {
        return Object.keys(this.customHardwareOptions).filter((name) =>
            this.customHardwareOptions[name].architecture === this.customProfileFields.architecture)
    }

    get customProcessor(): CustomProcessorOptions | null {
        return this.customHardwareOptions[this.customProfileFields.processor] ?? null
    }

    get customCanPinOptions(): string[] {
        return this.customProfileFields.communication === 'usb_to_canbus_bridge'
            ? this.customProcessor?.bridge_can ?? [] : this.customProcessor?.can ?? []
    }

    get customCanPinChoices(): Array<{ label: string; value: string }> {
        return this.customCanPinOptions.map((pair) => ({ label: `CAN bus (on ${pair})`, value: pair }))
    }

    get customCommunicationChoices(): Array<{ label: string; value: string }> {
        const options = this.customProcessor
        if (!options) return []
        const rp2040 = options.architecture === 'rp2040'
        return [
            ...(options.communications.includes('usb') ? [{ label: rp2040 ? 'USB' : 'USB (on PA11/PA12)', value: 'usb' }] : []),
            ...(options.communications.includes('canbus') ? options.can.map((pair) => ({
                label: `CAN bus (on ${pair})`, value: `canbus:${pair}`,
            })) : []),
            ...(options.communications.includes('usb_to_canbus_bridge') ? [{
                label: rp2040 ? 'USB to CAN bus bridge' : 'USB to CAN bus bridge (USB on PA11/PA12)',
                value: 'usb_to_canbus_bridge',
            }] : []),
        ]
    }

    get customCommunicationChoice(): string {
        return this.customProfileFields.communication === 'canbus'
            ? (this.customCanPins ? `canbus:${this.customCanPins}` : '')
            : this.customProfileFields.communication
    }

    set customCommunicationChoice(value: string) {
        const pair = value.startsWith('canbus:') ? value.slice('canbus:'.length) : ''
        const communication = pair ? 'canbus' : value
        if (this.customProfileFields.communication !== communication) {
            this.customProfileFields.communication = communication
            this.customCommunicationChanged()
        }
        if (pair) this.customCanPins = pair
    }

    get customKatapultCommunicationChoices(): Array<{ label: string; value: string }> {
        const options = this.customProcessor
        if (!options) return []
        if (options.architecture === 'rp2040') return [{ label: 'USB', value: 'usb' }]
        return [
            { label: 'USB (on PA11/PA12)', value: 'usb' },
            ...options.katapult_can.map((pair) => ({ label: `CAN bus (on ${pair})`, value: `canbus:${pair}` })),
        ]
    }

    get customKatapultCommunicationChoice(): string {
        return this.customProfileFields.bootloader_communication === 'canbus'
            ? (this.customKatapultCanPins ? `canbus:${this.customKatapultCanPins}` : '')
            : this.customProfileFields.bootloader_communication
    }

    set customKatapultCommunicationChoice(value: string) {
        const pair = value.startsWith('canbus:') ? value.slice('canbus:'.length) : ''
        const communication = pair ? 'canbus' : value
        if (this.customProfileFields.bootloader_communication !== communication) {
            this.customProfileFields.bootloader_communication = communication
            this.customKatapultCommunicationChanged()
        }
        if (pair) this.customKatapultCanPins = pair
    }

    get customBootloaderOffsets(): string[] {
        return this.customProfileFields.use_katapult
            ? this.customProcessor?.katapult_offsets ?? [] : this.customProcessor?.offsets ?? []
    }

    get customCanPins(): string {
        return this.customProfileFields.can_rx_pin && this.customProfileFields.can_tx_pin
            ? `${this.customProfileFields.can_rx_pin}/${this.customProfileFields.can_tx_pin}` : ''
    }

    set customCanPins(value: string) {
        const [rx, tx] = value ? value.split('/') : ['', '']
        this.customProfileFields.can_rx_pin = rx
        this.customProfileFields.can_tx_pin = tx
    }

    get customKatapultCanPins(): string {
        return this.customProfileFields.bootloader_can_rx_pin && this.customProfileFields.bootloader_can_tx_pin
            ? `${this.customProfileFields.bootloader_can_rx_pin}/${this.customProfileFields.bootloader_can_tx_pin}` : ''
    }

    set customKatapultCanPins(value: string) {
        const [rx, tx] = value ? value.split('/') : ['', '']
        this.customProfileFields.bootloader_can_rx_pin = rx
        this.customProfileFields.bootloader_can_tx_pin = tx
    }

    get customFlashMethods(): string[] {
        return this.customProfileFields.transport === 'usb'
            ? ['klipper_make_flash_usb', 'usb_make_flash', 'pending_verified_profile']
            : ['can_katapult', 'usb_katapult_or_make_flash', 'pending_verified_profile']
    }

    customArchitectureChanged() {
        this.customProfileFields.processor = ''
        this.customProfileFields.chip = ''
        this.customProfileFields.clock_reference = ''
        this.customProfileFields.bootloader_clock_reference = ''
        this.customProfileFields.bootloader_offset = ''
        this.customProfileFields.communication = 'usb'
        this.customProfileFields.bootloader_communication = 'usb'
        this.customProfileFields.usb_pins = this.customProfileFields.architecture === 'stm32' ? 'PA11/PA12' : ''
        this.customProfileFields.bootloader_usb_pins = this.customProfileFields.usb_pins
        this.customCommunicationChanged()
        this.customProfileFields.initial_flash_method = this.customProfileFields.architecture === 'rp2040'
            ? 'rp2040_bootsel_make_flash' : 'dfu_util'
    }

    customProcessorChanged() {
        const options = this.customProcessor
        if (!options) return
        this.customProfileFields.chip = options.chip
        if (!this.customBootloaderOffsets.includes(this.customProfileFields.bootloader_offset))
            this.customProfileFields.bootloader_offset = this.customBootloaderOffsets[0] ?? ''
        if (!options.clock_references.includes(this.customProfileFields.clock_reference))
            this.customProfileFields.clock_reference = options.clock_references[0] ?? ''
        if (!options.clock_references.includes(this.customProfileFields.bootloader_clock_reference))
            this.customProfileFields.bootloader_clock_reference = options.clock_references[0] ?? ''
        if (!options.communications.includes(this.customProfileFields.communication))
            this.customProfileFields.communication = options.communications[0]
        if (options.architecture === 'rp2040') this.customProfileFields.bootloader_communication = 'usb'
        if (!options.katapult_can.includes(this.customKatapultCanPins)) this.customKatapultCanPins = ''
        this.customCommunicationChanged()
        this.customOffsetChanged()
    }

    customCommunicationChanged() {
        const fields = this.customProfileFields
        fields.transport = fields.communication === 'usb' ? 'usb' : 'can'
        fields.flash_method = fields.transport === 'usb' ? 'klipper_make_flash_usb' : 'can_katapult'
        if (!this.customCanPinOptions.includes(this.customCanPins)) this.customCanPins = ''
        if (fields.communication !== 'canbus') fields.usb_pins = fields.architecture === 'stm32' ? 'PA11/PA12' : ''
    }

    customOffsetChanged() {
        this.customProfileFields.application_start_offset = this.customProfileFields.bootloader_offset
        if (this.customProfileFields.bootloader_offset === 'No bootloader')
            this.customProfileFields.use_katapult = false
    }

    customKatapultChanged() {
        if (!this.customBootloaderOffsets.includes(this.customProfileFields.bootloader_offset))
            this.customProfileFields.bootloader_offset = this.customBootloaderOffsets[0] ?? ''
        this.customOffsetChanged()
    }

    customKatapultCommunicationChanged() {
        if (this.customProfileFields.bootloader_communication === 'usb')
            this.customProfileFields.bootloader_usb_pins = 'PA11/PA12'
        else if (!this.customProcessor?.katapult_can.includes(this.customKatapultCanPins)) this.customKatapultCanPins = ''
    }

    get versionOptions(): FirmwareVersionOption[] {
        return (this.status?.firmware_source?.repositories?.version_options ?? []).filter((option) => {
            return option.available !== false || option.value !== 'previous_artifact'
        })
    }

    get groupedVersionOptions(): Array<FirmwareVersionOption | { header: string }> {
        const groups: Array<FirmwareVersionOption | { header: string }> = []
        for (const [kinds, title] of [
            [['current', 'branch'], 'Current and branch'],
            [['commit'], 'Recent changes'],
            [['tag'], 'Release versions'],
        ] as Array<[string[], string]>) {
            const options = this.versionOptions.filter((option) => kinds.includes(option.kind))
            if (options.length) groups.push({ header: title }, ...options)
        }
        return groups
    }

    get updateAvailable(): boolean {
        return this.status?.firmware_source?.repositories?.update_available ?? false
    }

    get firmwareSummary(): string {
        if (!this.versionOptions.length) return this.$t('Machine.McuUpdateManagerPanel.NoVersions').toString()
        if (this.updateAvailable) return this.$t('Machine.McuUpdateManagerPanel.UpdateAvailable').toString()

        return this.$t('Machine.McuUpdateManagerPanel.UpToDate').toString()
    }

    get lastScanText(): string {
        const value = this.status?.discovery?.scanned_at
        if (!value) return this.$t('Machine.McuUpdateManagerPanel.NeverScanned').toString()
        return this.$t('Machine.McuUpdateManagerPanel.LastScan', {
            time: new Date(value).toLocaleString(),
        }).toString()
    }

    get scanPhaseLabel(): string {
        const keys = ['ScanPrinterCfg', 'ScanUsb', 'ScanDfu', 'ScanCan', 'ScanRuntime']
        return this.$t(
            `Machine.McuUpdateManagerPanel.${keys[Math.min(this.scanPhaseIndex, keys.length - 1)]}`
        ).toString()
    }

    get canSwitchFirmwareRef(): boolean {
        return !!this.selectedFirmwareRef && !['current', 'previous_artifact'].includes(this.selectedFirmwareRef)
    }

    transportColor(transport?: string): string {
        if ((transport ?? '').toLowerCase() === 'can') return 'primary'
        if ((transport ?? '').toLowerCase() === 'usb') return 'info'
        if ((transport ?? '').toLowerCase() === 'dfu') return 'warning'

        return 'grey'
    }

    confirmationLabel(device: McuUpdateManagerDevice): string {
        if (device.confirmation_status === 'confirmed')
            return this.$t('Machine.McuUpdateManagerPanel.Confirmed').toString()

        return this.$t('Machine.McuUpdateManagerPanel.NeedsConfirmation').toString()
    }

    deviceProfileName(device: McuUpdateManagerDevice): string {
        if (device.confirmed_profile) return device.confirmed_profile
        if (this.isDfuDevice(device)) return ''

        return this.recommendedProfile(device)?.name ?? this.recommendedProfile(device)?.id ?? ''
    }

    recommendedProfile(device: McuUpdateManagerDevice): McuUpdateManagerProfileMatch | null {
        if (this.isDfuDevice(device)) return null
        return device.likely_profiles?.find((match) => {
            const profile = this.status?.profile_catalog?.find((item) => item.id === match.id)
            return !!profile && (this.isCartographer(device) ? this.isCartographerProfile(profile) :
                !this.isCartographerProfile(profile) && profile.verification?.ready !== false)
        }) ?? null
    }

    profileConfidence(device: McuUpdateManagerDevice): { color: string; label: string } | null {
        const profile = this.recommendedProfile(device)
        if (!profile?.score) return null
        if (profile.score >= 90)
            return { color: 'success', label: this.$t('Machine.McuUpdateManagerPanel.ConfidenceHigh').toString() }
        if (profile.score >= 60)
            return { color: 'warning', label: this.$t('Machine.McuUpdateManagerPanel.ConfidenceMedium').toString() }
        return { color: 'error', label: this.$t('Machine.McuUpdateManagerPanel.ConfidenceLow').toString() }
    }

    profileReasonLabel(reason: string): string {
        const keys: Record<string, string> = {
            chip: 'ReasonChip',
            transport: 'ReasonTransport',
            mcu_name_hint: 'ReasonName',
            printer_cfg_pins: 'ReasonPins',
            custom_fallback: 'ReasonFallback',
            user_selection_required: 'ReasonManual',
        }
        return this.$t(`Machine.McuUpdateManagerPanel.${keys[reason] ?? 'ReasonOther'}`).toString()
    }

    artifactHistoryOptions(device: McuUpdateManagerDevice): Array<{ disabled: boolean; text: string; value: string }> {
        return (device.artifact_history ?? []).map((artifact) => ({
            disabled: artifact.exists === false || !artifact.ref,
            text: `${artifact.kind === 'last_good' ? this.$t('Machine.McuUpdateManagerPanel.LastKnownGood') : artifact.label}${
                artifact.created_at ? ` - ${new Date(artifact.created_at).toLocaleString()}` : ''
            }`,
            value: artifact.ref ?? '',
        }))
    }

    selectedArtifactRef(device: McuUpdateManagerDevice): string {
        return this.selectedArtifactRefs[device.id] ?? ''
    }

    setSelectedArtifactRef(device: McuUpdateManagerDevice, value: string) {
        this.$set(this.selectedArtifactRefs, device.id, value)
    }

    async flashSelectedArtifact(device: McuUpdateManagerDevice) {
        const firmwareRef = this.selectedArtifactRef(device)
        if (!firmwareRef) return
        if (!(await this.confirmAction(this.flashConfirmationText(device, firmwareRef)))) return
        await this.runRequest('flash', device, { firmware_ref: firmwareRef })
    }

    flashConfirmationText(device: McuUpdateManagerDevice, firmwareRef = this.selectedFirmwareRef): string {
        const artifact = (device.artifact_history ?? []).find((item) => item.ref === firmwareRef)
        return this.$t('Machine.McuUpdateManagerPanel.FlashSummary', {
            artifact: artifact?.label ?? device.firmware_state?.artifact_version ?? firmwareRef,
            current: device.firmware_version ?? this.$t('Machine.McuUpdateManagerPanel.UnknownVersion'),
            identity: device.canbus_uuid ?? device.serial ?? device.display_id ?? '-',
            name: device.name ?? device.id,
            profile: device.confirmed_profile ?? this.$t('Machine.McuUpdateManagerPanel.UnknownProfile'),
            transport: (device.transport ?? 'unknown').toUpperCase(),
        }).toString()
    }

    async copyPrinterCfg(device: McuUpdateManagerDevice) {
        if (!device.printer_cfg_snippet) return
        if (navigator.clipboard && window.isSecureContext) {
            await navigator.clipboard.writeText(device.printer_cfg_snippet)
        } else {
            const textarea = document.createElement('textarea')
            textarea.value = device.printer_cfg_snippet
            textarea.style.position = 'fixed'
            textarea.style.opacity = '0'
            document.body.appendChild(textarea)
            textarea.select()
            document.execCommand('copy')
            textarea.remove()
        }
        this.mcuToast('success', this.$t('Machine.McuUpdateManagerPanel.ConfigCopied').toString())
    }

    async downloadDeviceLog(device: McuUpdateManagerDevice) {
        try {
            const query = new URLSearchParams({ device_id: device.id })
            const result = await this.fetchApi<{ content: string; filename: string }>(
                `/machine/mcu-update-manager/log?${query.toString()}`
            )
            const url = URL.createObjectURL(new Blob([result.content], { type: 'text/plain;charset=utf-8' }))
            const link = document.createElement('a')
            link.href = url
            link.download = `${device.id}-${result.filename}`
            link.click()
            URL.revokeObjectURL(url)
        } catch (error) {
            this.errorMessage = error instanceof Error ? error.message : String(error)
        }
    }

    retryRecovery(device: McuUpdateManagerDevice) {
        if (device.artifact?.exists && device.actions?.can_flash) return this.flashDevice(device)
        return this.runDeviceAction('build', device)
    }

    recoveryText(device: McuUpdateManagerDevice): string {
        const key =
            device.recovery?.mode === 'dfu'
                ? 'RecoveryDfu'
                : device.recovery?.mode === 'usb'
                  ? 'RecoveryUsb'
                  : 'RecoveryCan'
        return this.$t(`Machine.McuUpdateManagerPanel.${key}`).toString()
    }

    dfuGuideSteps(device: McuUpdateManagerDevice): Array<{ key: string; label: string; state: string }> {
        const profileSelected = !!this.selectedHardwareProfile(device)
        const profileConfirmed = profileSelected && this.selectedHardwareProfile(device) === device.confirmed_profile
        const targetSelected = !!this.selectedDfuTarget(device)
        return [
            {
                key: 'detect',
                label: this.$t('Machine.McuUpdateManagerPanel.DfuStepDetected').toString(),
                state: 'done',
            },
            {
                key: 'profile',
                label: this.$t('Machine.McuUpdateManagerPanel.DfuStepProfile').toString(),
                state: profileConfirmed ? 'done' : profileSelected ? 'active' : 'pending',
            },
            {
                key: 'target',
                label: this.$t('Machine.McuUpdateManagerPanel.DfuStepTarget').toString(),
                state: targetSelected ? 'done' : profileConfirmed ? 'active' : 'pending',
            },
            {
                key: 'flash',
                label: this.$t('Machine.McuUpdateManagerPanel.DfuStepFlash').toString(),
                state: busyKey(this.busyAction, device.id, 'dfu_flash')
                    ? 'running'
                    : targetSelected
                      ? 'active'
                      : 'pending',
            },
        ]
    }

    canSelectHardwareProfile(device: McuUpdateManagerDevice): boolean {
        return !this.isCartographer(device) && this.hardwareProfileOptions(device).length > 0
    }

    hardwareProfileOptions(device: McuUpdateManagerDevice): Array<{ label: string; value: string }> {
        return (this.status?.profile_catalog ?? [])
            .filter((profile) => this.isCartographer(device) ? this.isCartographerProfile(profile) : !this.isCartographerProfile(profile))
            // Source-only catalog records are not build profiles. Keep a saved selection visible for repair.
            .filter((profile) => this.isCartographerProfile(profile) || profile.verification?.ready !== false ||
                !!(profile.settings?.klipper?.architecture && profile.settings.klipper.processor && profile.settings.klipper.communication) ||
                profile.id === device.confirmed_profile || profile.id === this.selectedHardwareProfileIds[device.id])
            .filter((profile) => !this.isDfuDevice(device) || profile.supports_dfu)
            .filter((profile) => !device.detected_chip || !profile.chips?.length ||
                profile.chips.some((chip) => chip.toLowerCase() === device.detected_chip?.toLowerCase()))
            .filter((profile) => this.isDfuDevice(device) || !device.transport || !profile.transports?.length ||
                profile.transports.includes(device.transport))
            .map((profile) => ({
                label: this.hardwareProfileLabel(profile),
                value: profile.id,
            }))
    }

    hardwareProfileLabel(profile: NonNullable<McuUpdateManagerStatus['profile_catalog']>[number]): string {
        const name = profile.name || profile.id
        const settings = profile.settings?.klipper
        const processor = typeof settings?.processor === 'string' ? settings.processor : ''
        const modes: Record<string, string> = { usb: 'USB', canbus: 'CAN', usb_to_canbus_bridge: 'USB-CAN bridge' }
        const communication = typeof settings?.communication === 'string' ? settings.communication : ''
        const mode = modes[communication] || communication
        const details = [processor, mode].filter((value) => value && !name.toLowerCase().includes(value.toLowerCase()))
        return `${profile.custom ? 'Custom | ' : ''}${name}${details.length ? ` · ${details.join(' · ')}` : ''}${this.isCartographerProfile(profile) ? ' · Vendor firmware' : profile.verification?.ready === false ? ' (needs build settings)' : ''}`
    }

    isCartographerProfile(profile: NonNullable<McuUpdateManagerStatus['profile_catalog']>[number]): boolean {
        return profile.settings?.update_method === 'cartographer_prebuilt_bin'
    }

    canConfirmHardwareProfile(device: McuUpdateManagerDevice): boolean {
        const profile = this.selectedCatalogProfile(device)
        return !this.isDfuDevice(device) && !!profile &&
            this.hardwareProfileOptions(device).some((option) => option.value === profile.id) &&
            (this.isCartographer(device) ? this.isCartographerProfile(profile) && ['v2', 'v3', 'v4.0', 'v4.1', 'v4.2'].includes(this.cartographerRevision(device)) : profile.verification?.ready === true)
    }

    cartographerRevision(device: McuUpdateManagerDevice): string {
        return this.selectedCartographerRevisions[device.id] ?? device.vendor_firmware?.hardware?.confirmed_revision ?? ''
    }

    setCartographerRevision(device: McuUpdateManagerDevice, revision: string) {
        this.$set(this.selectedCartographerRevisions, device.id, revision)
    }

    selectedCatalogProfile(device: McuUpdateManagerDevice) {
        return this.status?.profile_catalog?.find((item) => item.id === this.selectedHardwareProfile(device))
    }

    profileSettingsRows(config?: Record<string, string | number | boolean>): Array<{ label: string; value: string }> {
        const fields: Array<[string, string]> = [
            ['architecture', 'Architecture'], ['processor', 'Processor'],
            ['clock_reference', 'Clock reference'], ['bootloader_offset', 'Bootloader offset'],
            ['application_start_offset', 'Application offset'], ['communication', 'Communication'],
            ['usb_pins', 'USB pins'], ['can_bitrate', 'CAN bitrate (build setting)'],
            ['gpio_pins_on_startup', 'Startup GPIO'], ['status_led_pin', 'Status LED'],
            ['support_double_click_reset', 'Double-click reset'],
        ]
        if (!config || !Object.keys(config).length) return [{ label: 'Configuration', value: 'Not specified' }]
        const rows = fields.filter(([key]) => config[key] !== undefined && config[key] !== '')
            .map(([key, label]) => ({ label, value: key === 'can_bitrate' && String(config[key]).includes('{{') ? 'Unknown' : String(config[key]) }))
        const rx = config.can_rx_pin ?? config.can_rx_gpio
        const tx = config.can_tx_pin ?? config.can_tx_gpio
        if (rx && tx) {
            const index = rows.findIndex((row) => row.label === 'USB pins')
            rows.splice(index < 0 ? rows.length : index, 0, {
                label: 'CAN bus interface (RX/TX)', value: `${rx}/${tx}`,
            })
        }
        return rows
    }

    selectedProfileIsCustom(device: McuUpdateManagerDevice): boolean {
        return !!this.status?.profile_catalog?.find(
            (item) => item.id === this.selectedHardwareProfile(device)
        )?.custom
    }

    async openCustomProfile(profileId = '', edit = false, deviceId = '') {
        this.profileEditorOpen = true
        this.customProfileError = ''
        this.customProfileDeviceId = deviceId
        this.editingCustomProfileId = edit ? profileId : ''
        this.customProfileTemplateId = edit ? '' : profileId
        this.customProfileFields = emptyCustomProfile()
        this.customHardwareOptions = {}
        await this.loadCustomHardwareOptions()
    }

    async loadCustomHardwareOptions() {
        this.customHardwareOptionsLoading = true
        this.customHardwareOptionsError = ''
        try {
            const options = await this.fetchApi<{ processors: Record<string, CustomProcessorOptions> }>(
                '/machine/mcu-update-manager/profile/options'
            )
            if (!options?.processors || !Object.keys(options.processors).length)
                throw new Error('The backend returned no processor options.')
            this.customHardwareOptions = options.processors
            const profileId = this.editingCustomProfileId || this.customProfileTemplateId
            if (profileId && !this.customProfileFields.processor)
                await this.loadCustomProfileTemplate(profileId)
        } catch (error) {
            this.customHardwareOptions = {}
            this.customHardwareOptionsError = this.formatError(error)
        } finally {
            this.customHardwareOptionsLoading = false
        }
    }

    async loadCustomProfileTemplate(profileId: string) {
        const requestId = ++this.customProfileTemplateRequestId
        if (!profileId) {
            this.customProfileFields = emptyCustomProfile()
            return
        }
        try {
            const detail = await this.fetchApi<{ fields: Partial<CustomProfileFields> }>(
                `/machine/mcu-update-manager/profile?profile_id=${encodeURIComponent(profileId)}`
            )
            if (requestId !== this.customProfileTemplateRequestId) return
            this.customProfileFields = {
                ...emptyCustomProfile(), ...detail.fields,
                name: this.editingCustomProfileId ? detail.fields.name ?? '' : `${detail.fields.name ?? profileId} Custom`,
            }
            this.customProfileError = ''
        } catch (error) {
            this.customProfileError = this.formatError(error)
            this.customProfileFields = emptyCustomProfile()
        }
    }

    async saveCustomProfile() {
        this.customProfileSaving = true
        this.customProfileError = ''
        try {
            const result = await this.fetchApi<{ profile: { id: string } }>(
                '/machine/mcu-update-manager/profile/save', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        fields_json: JSON.stringify(this.customProfileFields),
                        template_id: this.customProfileTemplateId,
                        profile_id: this.editingCustomProfileId,
                    }),
                }
            )
            this.profileEditorOpen = false
            await this.refresh()
            if (this.customProfileDeviceId) {
                this.$set(this.selectedHardwareProfileIds, this.customProfileDeviceId, result.profile.id)
            } else if (this.setupOpen) {
                const profile = this.status?.profile_catalog?.find((item) => item.id === result.profile.id)
                this.wizardVendor = profile?.vendor || ''
                this.wizardProfileId = result.profile.id
                this.wizardTarget = ''
                this.wizardScanned = false
            }
        } catch (error) {
            this.customProfileError = this.formatError(error)
        } finally {
            this.customProfileSaving = false
        }
    }

    selectedHardwareProfile(device: McuUpdateManagerDevice): string {
        if (this.isDfuDevice(device)) {
            return this.selectedHardwareProfileIds[device.id] ?? device.confirmed_profile ?? ''
        }
        return (
            this.selectedHardwareProfileIds[device.id] ??
            device.confirmed_profile ??
            this.recommendedProfile(device)?.id ??
            ''
        )
    }

    setSelectedHardwareProfile(device: McuUpdateManagerDevice, profileId: string) {
        this.$set(this.selectedHardwareProfileIds, device.id, profileId)
        if (this.isDfuDevice(device)) this.$delete(this.selectedDfuTargetKeys, device.id)
    }

    dfuTargetOptions(device: McuUpdateManagerDevice): Array<{ label: string; value: string }> {
        const profileId = this.selectedHardwareProfile(device)
        const profile = this.status?.profile_catalog?.find((item) => item.id === profileId)
        return (profile?.targets ?? []).map((target) => ({
            label: target.label,
            value: `${target.kind}:${target.communication}`,
        }))
    }

    selectedDfuTargetKey(device: McuUpdateManagerDevice): string {
        const selected = this.selectedDfuTargetKeys[device.id]
        if (selected) return selected

        const options = this.dfuTargetOptions(device)
        return options.length === 1 ? options[0].value : ''
    }

    setDfuTarget(device: McuUpdateManagerDevice, value: string) {
        this.$set(this.selectedDfuTargetKeys, device.id, value)
    }

    selectedDfuTarget(device: McuUpdateManagerDevice): { communication: string; kind: 'katapult' | 'klipper' } | null {
        const value = this.selectedDfuTargetKey(device)
        if (!value) return null
        const [kind, communication] = value.split(':')
        if (!communication || !['katapult', 'klipper'].includes(kind)) return null
        return { communication, kind: kind as 'katapult' | 'klipper' }
    }

    canFlashDfu(device: McuUpdateManagerDevice): boolean {
        return (
            !!device.confirmed_profile &&
            device.confirmed_profile === this.selectedHardwareProfile(device) &&
            !!this.selectedDfuTarget(device)
        )
    }

    async flashDfu(device: McuUpdateManagerDevice) {
        const target = this.selectedDfuTarget(device)
        if (!target || !device.confirmed_profile) return
        const confirmed = await this.confirmAction(
            this.$t('Machine.McuUpdateManagerPanel.DfuFlashQuestion', {
                target: this.dfuTargetOptions(device).find(
                    (item) => item.value === `${target.kind}:${target.communication}`
                )?.label,
            }).toString()
        )
        if (!confirmed) return
        await this.runRequest('dfu_flash', device, {
            communication: target.communication,
            firmware_kind: target.kind,
            profile_id: device.confirmed_profile,
        })
    }

    recommendationText(device: McuUpdateManagerDevice): string {
        const profile = this.recommendedProfile(device)
        const profileName = profile?.name ?? profile?.id ?? this.$t('Machine.McuUpdateManagerPanel.UnknownProfile')

        return this.$t('Machine.McuUpdateManagerPanel.RecommendProfile', { profile: profileName }).toString()
    }

    artifactText(device: McuUpdateManagerDevice): string {
        const artifact = device.artifact
        const profile =
            artifact?.profile?.name ?? artifact?.profile?.id ?? this.$t('Machine.McuUpdateManagerPanel.UnknownProfile')
        const size = artifact?.size
            ? `${Math.round(artifact.size / 1024)} KiB`
            : this.$t('Machine.McuUpdateManagerPanel.UnknownSize')

        return this.$t('Machine.McuUpdateManagerPanel.ArtifactReady', { profile, size }).toString()
    }

    firmwareStateAlertType(device: McuUpdateManagerDevice): string {
        if (device.firmware_state?.already_matching) return 'success'
        if (device.firmware_state?.needs_build) return 'warning'
        if (device.firmware_state?.needs_flash) return 'info'

        return 'info'
    }

    firmwareStateText(device: McuUpdateManagerDevice): string {
        const state = device.firmware_state
        if (!state) return ''
        if (state.already_matching) {
            return this.$t('Machine.McuUpdateManagerPanel.FirmwareAlreadyMatching', {
                version: state.runtime_version ?? this.$t('Machine.McuUpdateManagerPanel.UnknownVersion'),
            }).toString()
        }
        if (state.needs_build) return this.$t('Machine.McuUpdateManagerPanel.FirmwareNeedsBuild').toString()
        if (state.needs_flash) {
            return this.$t('Machine.McuUpdateManagerPanel.FirmwareNeedsFlash', {
                runtime: state.runtime_version ?? this.$t('Machine.McuUpdateManagerPanel.UnknownVersion'),
                artifact: state.artifact_version ?? this.$t('Machine.McuUpdateManagerPanel.UnknownVersion'),
            }).toString()
        }
        if (state.artifact_ready) return this.$t('Machine.McuUpdateManagerPanel.FirmwareArtifactReady').toString()

        return this.$t('Machine.McuUpdateManagerPanel.FirmwareStateUnknown').toString()
    }

    isCartographer(device: McuUpdateManagerDevice): boolean {
        return device.vendor_firmware?.manager === 'cartographer'
    }

    isDfuDevice(device: McuUpdateManagerDevice): boolean {
        return (device.transport ?? '').toLowerCase() === 'dfu'
    }

    isCartographerUsb(device: McuUpdateManagerDevice): boolean {
        return this.isCartographer(device) && (device.transport ?? '').toLowerCase() === 'usb'
    }

    isCartographerCan(device: McuUpdateManagerDevice): boolean {
        return this.isCartographer(device) && (device.transport ?? '').toLowerCase() === 'can'
    }

    isCartographerPendingCan(device: McuUpdateManagerDevice): boolean {
        return this.isCartographer(device) && (device.transport ?? '').toLowerCase() === 'pending_can'
    }

    isCartographerDfu(device: McuUpdateManagerDevice): boolean {
        return this.isCartographer(device) && (device.transport ?? '').toLowerCase() === 'dfu'
    }

    isCartographerFlashing(device: McuUpdateManagerDevice): boolean {
        return (
            busyKey(this.busyAction, device.id, 'cartographer_usb_to_can') ||
            busyKey(this.busyAction, device.id, 'cartographer_flash') ||
            busyKey(this.busyAction, device.id, 'cartographer_dfu_flash')
        )
    }

    activeCartographerWorkflowSteps(
        device: McuUpdateManagerDevice
    ): Array<{ key: string; label: string; state: string }> {
        if (!this.isCartographerFlashing(device) && !this.isCartographerPendingCan(device)) return []

        return this.cartographerWorkflowSteps(device)
    }

    activeStandardWorkflowSteps(device: McuUpdateManagerDevice): Array<{ key: string; label: string; state: string }> {
        if (busyKey(this.busyAction, device.id, 'build'))
            return this.operationWorkflowSteps(device) || this.standardBuildWorkflowSteps()
        if (busyKey(this.busyAction, device.id, 'flash'))
            return this.operationWorkflowSteps(device) || this.standardFlashWorkflowSteps(device)
        if (busyKey(this.busyAction, device.id, 'verify')) return this.standardVerifyWorkflowSteps()

        return []
    }

    operationWorkflowSteps(
        device: McuUpdateManagerDevice
    ): Array<{ key: string; label: string; state: string }> | null {
        const steps = device.last_operation?.steps ?? []
        if (!steps.length) return null

        return steps.map((step) => ({
            key: step.id ?? step.label ?? 'step',
            label: step.label ?? step.id ?? 'Step',
            state: this.operationStepState(step.status),
        }))
    }

    operationStepState(status?: string): string {
        if (status === 'done') return 'done'
        if (status === 'running') return 'running'
        if (status === 'failed') return 'failed'

        return 'pending'
    }

    standardBuildWorkflowSteps(): Array<{ key: string; label: string; state: string }> {
        return [
            {
                key: 'prepare',
                label: this.$t('Machine.McuUpdateManagerPanel.StepBuildPrepare').toString(),
                state: 'running',
            },
            {
                key: 'checkout',
                label: this.$t('Machine.McuUpdateManagerPanel.StepBuildCheckout').toString(),
                state: 'pending',
            },
            {
                key: 'config',
                label: this.$t('Machine.McuUpdateManagerPanel.StepBuildConfig').toString(),
                state: 'pending',
            },
            {
                key: 'compile',
                label: this.$t('Machine.McuUpdateManagerPanel.StepBuildCompile').toString(),
                state: 'pending',
            },
            {
                key: 'artifact',
                label: this.$t('Machine.McuUpdateManagerPanel.StepBuildArtifact').toString(),
                state: 'pending',
            },
        ]
    }

    standardFlashWorkflowSteps(device: McuUpdateManagerDevice): Array<{ key: string; label: string; state: string }> {
        if (this.isUsbCanBridgeProfile(device)) {
            return [
                {
                    key: 'stop_klipper',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashStopKlipper').toString(),
                    state: 'running',
                },
                {
                    key: 'enter_katapult',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashEnterKatapult').toString(),
                    state: 'pending',
                },
                {
                    key: 'wait_usb_katapult',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashWaitUsbKatapult').toString(),
                    state: 'pending',
                },
                {
                    key: 'flash_firmware',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashUsbKatapultFirmware').toString(),
                    state: 'pending',
                },
                {
                    key: 'verify_klipper',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashVerifyCanUuid').toString(),
                    state: 'pending',
                },
                {
                    key: 'start_klipper',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashStartKlipper').toString(),
                    state: 'pending',
                },
            ]
        }

        return [
            {
                key: 'stop_klipper',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashStopKlipper').toString(),
                state: 'running',
            },
            {
                key: 'enter_katapult',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashEnterKatapult').toString(),
                state: 'pending',
            },
            {
                key: 'verify_katapult',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashVerifyKatapult').toString(),
                state: 'pending',
            },
            {
                key: 'flash_firmware',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashFirmware').toString(),
                state: 'pending',
            },
            {
                key: 'verify_klipper',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashVerifyKlipper').toString(),
                state: 'pending',
            },
            {
                key: 'start_klipper',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashStartKlipper').toString(),
                state: 'pending',
            },
        ]
    }

    isUsbCanBridgeProfile(device: McuUpdateManagerDevice): boolean {
        return (
            (device.confirmed_profile ?? '').includes('usb_can_bridge') ||
            (device.confirmed_profile ?? '').includes('stm32h723_can')
        )
    }

    standardVerifyWorkflowSteps(): Array<{ key: string; label: string; state: string }> {
        return [
            {
                key: 'query',
                label: this.$t('Machine.McuUpdateManagerPanel.StepVerifyQuery').toString(),
                state: 'running',
            },
            {
                key: 'compare',
                label: this.$t('Machine.McuUpdateManagerPanel.StepVerifyCompare').toString(),
                state: 'pending',
            },
        ]
    }

    cartographerWorkflowSteps(device: McuUpdateManagerDevice): Array<{ key: string; label: string; state: string }> {
        const usb = this.isCartographerUsb(device)
        const can = this.isCartographerCan(device)
        const pendingCan = this.isCartographerPendingCan(device)
        const runningUsb = busyKey(this.busyAction, device.id, 'cartographer_usb_to_can')
        const runningFlash = busyKey(this.busyAction, device.id, 'cartographer_flash')

        return [
            {
                key: 'usb_deployer',
                label: this.$t('Machine.McuUpdateManagerPanel.CartographerStepUsbDeployer').toString(),
                state: can || pendingCan ? 'done' : runningUsb ? 'running' : usb ? 'active' : 'pending',
            },
            {
                key: 'reconnect_can',
                label: this.$t('Machine.McuUpdateManagerPanel.CartographerStepReconnectCan').toString(),
                state:
                    can || (pendingCan && device.canbus_uuid)
                        ? 'done'
                        : pendingCan
                          ? 'active'
                          : usb
                            ? 'pending'
                            : 'active',
            },
            {
                key: 'confirm_can',
                label: this.$t('Machine.McuUpdateManagerPanel.CartographerStepConfirmCan').toString(),
                state:
                    can && device.confirmation_status === 'confirmed'
                        ? 'done'
                        : pendingCan && device.canbus_uuid
                          ? 'done'
                          : can
                            ? 'active'
                            : 'pending',
            },
            {
                key: 'flash_can',
                label: this.$t('Machine.McuUpdateManagerPanel.CartographerStepFlashCan').toString(),
                state:
                    runningFlash || runningUsb
                        ? 'running'
                        : pendingCan && device.canbus_uuid
                          ? 'active'
                          : can && device.confirmation_status === 'confirmed'
                            ? 'active'
                            : 'pending',
            },
        ]
    }

    workflowStepIcon(state: string): string {
        if (state === 'done') return this.mdiCheckCircle
        if (state === 'running') return this.mdiProgressClock

        return this.mdiCheckboxBlankCircleOutline
    }

    workflowStepColor(state: string): string {
        if (state === 'done') return 'green'
        if (state === 'failed') return 'error'
        if (state === 'running' || state === 'active') return 'warning'

        return 'grey'
    }

    cartographerVersionOptions(device: McuUpdateManagerDevice): FirmwareVersionOption[] {
        return (device.vendor_firmware?.available_versions ?? []).flatMap((option) => {
            const version = option.version ?? ''
            const firmware = option.firmware ?? {}
            const variants: Array<'full' | 'lite'> = []
            if (firmware.full) variants.push('full')
            if (firmware.lite) variants.push('lite')

            return variants.map((flavour) => ({
                flavour,
                kind: 'cartographer',
                label:
                    flavour === 'lite'
                        ? this.$t('Machine.McuUpdateManagerPanel.CartographerFirmwareLiteLabel', { version }).toString()
                        : (option.label ?? `Cartographer ${version}`),
                value: this.cartographerFirmwareKey(version, flavour),
            }))
        })
    }

    cartographerFirmwareKey(version: string, flavour: 'full' | 'lite' = 'full'): string {
        return `${version}:${flavour}`
    }

    parseCartographerFirmwareKey(value: string): { version: string; flavour: 'full' | 'lite' } {
        const [version, rawFlavour] = value.split(':')

        return { version, flavour: rawFlavour === 'lite' ? 'lite' : 'full' }
    }

    setCartographerFirmwareKey(device: McuUpdateManagerDevice, value: string) {
        this.$set(this.selectedCartographerFirmwareKeys, device.id, value)
    }

    selectedCartographerVersion(device: McuUpdateManagerDevice): string {
        return this.selectedCartographerFirmware(device).version
    }

    selectedCartographerFlavour(device: McuUpdateManagerDevice): 'full' | 'lite' {
        return this.selectedCartographerFirmware(device).flavour
    }

    selectedCartographerFirmware(device: McuUpdateManagerDevice): { version: string; flavour: 'full' | 'lite' } {
        const selectedKey = this.selectedCartographerFirmwareKeys[device.id]
        if (selectedKey) return this.parseCartographerFirmwareKey(selectedKey)

        const version = device.vendor_firmware?.selected?.version ?? ''
        const flavour = this.cartographerOptionHasFlavour(device, version, 'full') ? 'full' : 'lite'

        return { version, flavour }
    }

    cartographerOptionHasFlavour(device: McuUpdateManagerDevice, version: string, flavour: 'full' | 'lite'): boolean {
        const option = device.vendor_firmware?.available_versions?.find((item) => item.version === version)

        return !!option?.firmware?.[flavour]
    }

    canFlashDevice(device: McuUpdateManagerDevice): boolean {
        if (this.isCartographer(device)) {
            if (this.isCartographerUsb(device)) return false

            return !!device.actions?.vendor_flash_ready && !!this.selectedCartographerVersion(device)
        }

        return !!device.actions?.can_flash
    }

    async flashDevice(device: McuUpdateManagerDevice) {
        if (this.isCartographer(device)) {
            await this.runRequest('cartographer_flash', device, {
                firmware_version: this.selectedCartographerVersion(device),
                flavour: this.selectedCartographerFlavour(device),
            })
            return
        }

        if (!(await this.confirmAction(this.flashConfirmationText(device)))) return
        await this.runDeviceAction('flash', device)
    }

    async updateCartographerUsbFirmware(device: McuUpdateManagerDevice) {
        const confirmed = await this.confirmAction(
            this.$t('Machine.McuUpdateManagerPanel.CartographerUsbUpdateQuestion', {
                version: this.selectedCartographerVersion(device),
            }).toString()
        )
        if (!confirmed) return

        await this.runRequest('cartographer_flash', device, {
            firmware_version: this.selectedCartographerVersion(device),
            flavour: this.selectedCartographerFlavour(device),
        })
    }

    async switchCartographerUsbToCan(device: McuUpdateManagerDevice) {
        const confirmed = await this.confirmAction(
            this.$t('Machine.McuUpdateManagerPanel.CartographerUsbToCanQuestion').toString()
        )
        if (!confirmed) return

        await this.runRequest('cartographer_usb_to_can', device, {
            phase: 'deploy_katapult',
            device_serial: device.serial,
        })
    }

    async flashCartographerUsbToCanFirmware(device: McuUpdateManagerDevice) {
        if (!device.workflow?.conversion_id || !device.canbus_uuid) return
        const confirmed = await this.confirmAction(
            'Confirm this is the probe you physically reconnected. A new CAN UUID alone cannot identify a Cartographer.\n\n' + this.$t('Machine.McuUpdateManagerPanel.CartographerFlashCanAfterReconnectQuestion', {
                uuid: device.canbus_uuid,
                version: this.selectedCartographerVersion(device),
            }).toString()
        )
        if (!confirmed) return

        await this.runRequest('cartographer_usb_to_can', device, {
            phase: 'flash_can',
            conversion_id: device.workflow.conversion_id,
            canbus_uuid: device.canbus_uuid,
            firmware_version: this.selectedCartographerVersion(device),
            flavour: this.selectedCartographerFlavour(device),
        })
    }

    cartographerDfuVersion(device: McuUpdateManagerDevice, targetProtocol: 'USB' | 'CAN'): string {
        return device.vendor_firmware?.dfu_available_versions?.[targetProtocol]?.[0]?.version ?? ''
    }

    cartographerCanToUsbVersion(device: McuUpdateManagerDevice): string {
        const available = device.vendor_firmware?.can_to_usb?.available_versions ?? []
        const selected = this.selectedCartographerVersion(device)
        const exact = available.find((option) => option.version === selected)

        return exact?.version ?? available[0]?.version ?? ''
    }

    async flashCartographerCanToUsb(device: McuUpdateManagerDevice) {
        const version = this.cartographerCanToUsbVersion(device)
        const confirmed = await this.confirmAction(
            this.$t('Machine.McuUpdateManagerPanel.CartographerCanToUsbQuestion', {
                version,
                uuid: device.canbus_uuid,
            }).toString()
        )
        if (!confirmed) return

        await this.runRequest('cartographer_flash', device, {
            firmware_version: version,
            flavour: 'full',
            target_protocol: 'USB',
        })
    }

    async flashCartographerDfu(device: McuUpdateManagerDevice, targetProtocol: 'USB' | 'CAN') {
        const version = this.cartographerDfuVersion(device, targetProtocol)
        const revision = this.cartographerRevision(device)
        if (!version || !['v2', 'v3', 'v4.0', 'v4.1', 'v4.2'].includes(revision)) {
            this.errorMessage = 'Select the exact Cartographer revision and firmware before flashing.'
            return
        }
        const confirmed = await this.confirmAction(
            this.$t('Machine.McuUpdateManagerPanel.CartographerDfuQuestion', {
                target: targetProtocol,
                version,
            }).toString()
        )
        if (!confirmed) return

        await this.runRequest('cartographer_dfu_flash', device, {
            firmware_version: version,
            target_protocol: targetProtocol,
            probe_version: ['v2', 'v3'].includes(revision) ? 'v3' : 'v4',
            hardware_revision: revision,
            flavour: 'full',
        })
    }

    refresh(checkUpdates = false): Promise<void> {
        if (this.refreshPromise) return this.refreshPromise

        this.refreshPromise = this.performRefresh(checkUpdates)
        return this.refreshPromise
    }

    async performRefresh(checkUpdates = false) {
        this.loading = true
        this.startScanProgress()

        try {
            const path = '/machine/mcu-update-manager/status' + (checkUpdates ? '?refresh_repositories=true' : '?configured_only=true')
            const status = await this.fetchApi<McuUpdateManagerStatus>(path)
            this.status = status
            await this.refreshAldisStatus()
            this.errorMessage = ''
            this.selectedFirmwareRef = status.firmware_source?.ref ?? this.selectedFirmwareRef
            this.syncSelectedCartographerVersions()
            // A refresh triggered by a completed operation must not await its own poll.
            if (!this.operationRefreshPromise) await this.restoreCachedOperation()
        } catch (error) {
            this.errorMessage = this.formatError(error)
        } finally {
            this.loading = false
            this.loaded = true
            this.refreshPromise = null
            this.stopScanProgress()
        }
    }

    async refreshAldisStatus() {
        try {
            const extensions = await this.mcuListAgents()
            if (!extensions.agents.some((agent) => agent.name === 'aldis')) {
                this.aldisMessage = 'Aldis agent is not connected.'
                this.aldisBlocker = this.aldisMessage
                if (this.aldisRunning) this.aldisTimer = window.setTimeout(() => this.refreshAldisStatus(), 5000)
                return
            }
            const result = await this.mcuAgentRequest({
                agent: 'aldis', method: 'status', arguments: null,
            }) as { api_version?: number; host?: { software_version?: string }; mcus?: Array<{ name: string; state: string; message?: string; actions?: string[] }>; blocker?: { message?: string } | null; run?: { run_id?: string; state?: string; messages?: Array<{ message?: string; mcu?: string | null }>; result?: Record<string, unknown> | null } | null }
            if (result.api_version !== 1 || !Array.isArray(result.mcus)) {
                this.aldisMessage = 'Aldis returned an unsupported API version or invalid status.'
                this.aldisBlocker = this.aldisMessage
                return
            }
            const reportedMcus = result.mcus.filter((mcu) => mcu && typeof mcu.name === 'string' && typeof mcu.state === 'string')
            if (reportedMcus.length || result.run?.state !== 'running') this.aldisMcus = reportedMcus
            this.aldisHostVersion = result.host?.software_version || ''
            this.aldisBlocker = result.blocker?.message || ''
            this.aldisRunning = result.run?.state === 'running'
            this.aldisRunId = result.run?.run_id || ''
            this.aldisRunResult = result.run?.result || null
            this.aldisRunMessages = (result.run?.messages || []).map((item) => `${item.mcu ? `${item.mcu}: ` : ''}${item.message || ''}`)
            if (this.aldisRunning && this.operationKind !== 'aldis') this.openOperation('Aldis', 'aldis')
            if (this.operationKind === 'aldis' && result.run) {
                this.operationRunning = this.aldisRunning
                this.operationPhase = this.aldisRunning ? 'Updating' : 'Finished'
                this.operationError = result.run.result?.outcome === 'failed' ? 'Aldis reported a failed update. See the per-device results and log.' : ''
            }
            this.aldisMessage = this.aldisBlocker
            if (this.aldisTimer !== null) window.clearTimeout(this.aldisTimer)
            this.aldisTimer = this.aldisRunning ? window.setTimeout(() => this.refreshAldisStatus(), 2000) : null
        } catch (error) {
            this.aldisMessage = `Aldis status unavailable: ${this.formatError(error)}`
            this.aldisBlocker = this.aldisMessage
            if (this.aldisRunning) this.aldisTimer = window.setTimeout(() => this.refreshAldisStatus(), 5000)
        }
    }

    aldisDevice(device: McuUpdateManagerDevice) {
        const normalize = (value: string) => value.trim().toLowerCase().replace(/^mcu\s+/, '')
        const name = normalize(String(device.name || device.id))
        return this.aldisMcus.find((mcu) => normalize(mcu.name) === name)
    }

    aldisCanUpdate(device: McuUpdateManagerDevice): boolean {
        const mcu = this.aldisDevice(device)
        return !this.isCartographer(device) && !device.actions?.vendor_managed && !this.aldisBlocker && mcu?.state === 'update_available' && Array.isArray(mcu.actions) && mcu.actions.includes('update')
    }

    aldisFirmwareNewer(device: McuUpdateManagerDevice): boolean {
        const mcu = this.aldisDevice(device)
        return !this.isCartographer(device) && !device.actions?.vendor_managed && mcu?.state === 'current' &&
            typeof mcu.message === 'string' && mcu.message.includes('newer than')
    }

    aldisCanDowngrade(device: McuUpdateManagerDevice): boolean {
        return this.aldisFirmwareNewer(device) && !!this.aldisHostVersion && !this.aldisBlocker
    }

    async downgradeWithAldis(device: McuUpdateManagerDevice) {
        if (this.busy || this.aldisRunning || this.printerIsPrinting || !this.aldisCanDowngrade(device)) return
        const mcu = this.aldisDevice(device)
        if (!mcu) return
        this.singleUpdateKind = 'downgrade'
        this.singleUpdateDeviceId = device.id
        this.singleUpdateDeviceName = mcu.name
        this.singleUpdateProfileId = ''
        this.singleUpdateProfileName = ''
        this.singleUpdateSettings = []
        this.singleUpdateTarget = this.aldisHostVersion
        this.singleUpdateConfirmed = false
        this.updateReviewOpen = true
    }

    canUpdateLegacy(device: McuUpdateManagerDevice): boolean {
        return this.aldisDevice(device)?.state === 'unsupported_legacy' && device.confirmed_by_user === true &&
            !!device.actions?.can_build && !!device.actions?.can_flash && !device.actions?.vendor_managed
    }

    async updateLegacy(device: McuUpdateManagerDevice) {
        if (this.busy || this.aldisRunning || this.printerIsPrinting || !this.canUpdateLegacy(device)) return
        const profile = this.status?.profile_catalog?.find((item) => item.id === device.confirmed_profile)
        if (!profile) return
        this.singleUpdatePlanToken = ''
        this.singleUpdateSourceCommit = ''
        const target = this.aldisHostVersion || 'current host version'
        this.busy = true
        this.errorMessage = ''
        try {
            // Obtain the immutable server plan before the user's single review.
            const plan = await this.fetchApi<{ status?: string; confirmation_token?: string; source_commit?: string }>(
                '/machine/mcu-update-manager/update_legacy', {
                    method: 'POST', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ device_id: device.id, firmware_ref: 'current' }),
                }, true)
            if (plan.status !== 'confirmation_required' || !plan.confirmation_token || !/^[a-f0-9]{40}$/i.test(plan.source_commit || ''))
                throw new Error('A matching backend flash plan is required. Update the backend and review again.')
            const current = this.devices.find((item) => item.id === device.id)
            const currentProfile = current && this.selectedCatalogProfile(current)
            if (!current || !this.canUpdateLegacy(current) || current.confirmed_profile !== profile.id ||
                (this.aldisHostVersion || 'current host version') !== target ||
                JSON.stringify(currentProfile?.settings) !== JSON.stringify(profile.settings))
                throw new Error('Device or update settings changed. Review the update again.')
            this.singleUpdateKind = 'legacy'
            this.singleUpdateDeviceId = device.id
            this.singleUpdateDeviceName = device.name || device.id
            this.singleUpdateProfileId = device.confirmed_profile || ''
            this.singleUpdateProfileName = profile.name || this.singleUpdateProfileId
            this.singleUpdateSettings = this.profileSettingsRows(profile.settings?.klipper)
            this.singleUpdateTarget = target
            this.singleUpdatePlanToken = plan.confirmation_token
            this.singleUpdateSourceCommit = plan.source_commit || ''
            this.singleUpdateConfirmed = false
            this.updateReviewOpen = true
        } catch (error) {
            this.errorMessage = this.formatError(error)
        } finally { this.busy = false }
    }

    basicHardwareName(device: McuUpdateManagerDevice): string {
        return this.selectedCatalogProfile(device)?.name || this.deviceProfileName(device) || device.detected_chip || 'Unknown hardware'
    }

    basicVersionText(device: McuUpdateManagerDevice): string {
        const current = device.firmware_version || 'Unknown version'
        const mcu = this.aldisDevice(device)
        if ((mcu?.state === 'update_available' || this.canUpdateLegacy(device)) && this.aldisHostVersion && current !== this.aldisHostVersion) return `${current} → ${this.aldisHostVersion}`
        if (this.aldisFirmwareNewer(device) && this.aldisHostVersion) return `${current} → ${this.aldisHostVersion}`
        return current
    }

    get aldisUpdateCandidates(): McuUpdateManagerDevice[] {
        return this.devices.filter((device) => this.aldisCanUpdate(device))
    }

    openBulkReview() {
        if (this.busy || this.aldisRunning || this.printerIsPrinting || !this.aldisUpdateCandidates.length) return
        this.pendingUpdateNames = [...new Set(this.aldisUpdateCandidates.map((device) => this.aldisDevice(device)?.name).filter((name): name is string => !!name))]
        this.updateAllConfirmed = false
        this.bulkReviewOpen = this.pendingUpdateNames.length > 0
    }

    async updateAllWithAldis() {
        if (!this.bulkReviewOpen || !this.updateAllConfirmed || this.busy || this.aldisRunning || this.printerIsPrinting) return
        const allowed = new Set(this.aldisUpdateCandidates.map((device) => this.aldisDevice(device)?.name))
        const names = this.pendingUpdateNames.slice()
        if (!names.length || names.some((name) => !allowed.has(name))) {
            this.bulkReviewOpen = false
            this.aldisMessage = 'Device eligibility changed. Check devices again before updating.'
            return
        }
        this.bulkReviewOpen = false
        this.aldisRunning = true
        this.aldisRunMessages = []
        this.openOperation(names.join(', '), 'aldis')
        try {
            await this.mcuAgentRequest({
                agent: 'aldis', method: 'update', arguments: { mcus: names },
            })
            await this.refreshAldisStatus()
        } catch (error) {
            this.aldisRunning = false
            this.aldisMessage = `Aldis update failed: ${this.formatError(error)}`
            this.operationRunning = false
            this.operationError = this.aldisMessage
        }
    }

    async updateWithAldis(device: McuUpdateManagerDevice) {
        if (this.busy || this.aldisRunning || this.printerIsPrinting || !this.aldisCanUpdate(device)) return
        const mcu = this.aldisDevice(device)
        if (!mcu) return
        this.singleUpdateKind = 'aldis'
        this.singleUpdateDeviceId = device.id
        this.singleUpdateDeviceName = mcu.name
        this.singleUpdateProfileId = ''
        this.singleUpdateProfileName = ''
        this.singleUpdateSettings = []
        this.singleUpdateTarget = this.aldisHostVersion || 'current host version'
        this.singleUpdateConfirmed = false
        this.updateReviewOpen = true
    }

    async confirmSingleUpdate() {
        if (!this.updateReviewOpen || !this.singleUpdateConfirmed || this.busy || this.aldisRunning || this.printerIsPrinting) return
        if (this.singleUpdateKind === 'downgrade') {
            this.busy = true
            try { await this.refreshAldisStatus() } finally { this.busy = false }
            if (!this.updateReviewOpen || !this.singleUpdateConfirmed || this.aldisRunning || this.printerIsPrinting) return
        }
        const device = this.devices.find((item) => item.id === this.singleUpdateDeviceId)
        if (!device || (this.singleUpdateKind === 'legacy' && (!this.canUpdateLegacy(device) || device.confirmed_profile !== this.singleUpdateProfileId)) ||
            (this.singleUpdateKind === 'aldis' && !this.aldisCanUpdate(device)) ||
            (this.singleUpdateKind === 'downgrade' && !this.aldisCanDowngrade(device)) ||
            (this.aldisHostVersion || 'current host version') !== this.singleUpdateTarget) {
            this.updateReviewOpen = false
            this.errorMessage = 'Device or update settings changed. Check devices again before updating.'
            return
        }
        if (this.singleUpdateKind === 'legacy') {
            const profile = this.status?.profile_catalog?.find((item) => item.id === this.singleUpdateProfileId)
            if (!this.singleUpdatePlanToken || !profile || JSON.stringify(this.profileSettingsRows(profile.settings?.klipper)) !== JSON.stringify(this.singleUpdateSettings)) {
                this.updateReviewOpen = false
                this.errorMessage = 'Profile settings changed. Review the update again.'
                return
            }
            this.updateReviewOpen = false
            const token = this.singleUpdatePlanToken
            this.singleUpdatePlanToken = ''
            await this.runRequest('update_legacy', device, { firmware_ref: 'current', confirmation_token: token })
            return
        }
        const mcu = this.aldisDevice(device)
        if (!mcu || mcu.name !== this.singleUpdateDeviceName) return
        this.updateReviewOpen = false
        this.aldisRunning = true
        this.aldisRunMessages = []
        this.openOperation(mcu.name, 'aldis')
        try {
            await this.mcuAgentRequest({
                agent: 'aldis', method: 'update', arguments: this.singleUpdateKind === 'downgrade' ? { mcus: [mcu.name], allow_downgrade: true } : { mcus: [mcu.name] },
            })
            await this.refreshAldisStatus()
        } catch (error) {
            this.aldisRunning = false
            this.aldisMessage = `Aldis update failed: ${this.formatError(error)}`
            this.operationRunning = false
            this.operationError = this.aldisMessage
        }
    }

    startScanProgress() {
        this.stopScanProgress()
        this.scanPhaseIndex = 0
        this.scanPhaseTimer = window.setInterval(() => {
            if (this.scanPhaseIndex < 4) this.scanPhaseIndex += 1
        }, 650)
    }

    stopScanProgress() {
        if (this.scanPhaseTimer !== null) window.clearInterval(this.scanPhaseTimer)
        this.scanPhaseTimer = null
    }

    async confirmDevice(device: McuUpdateManagerDevice) {
        const profileId = this.selectedHardwareProfile(device)
        if (!profileId) return

        if (!this.canConfirmHardwareProfile(device)) return
        await this.runRequest('confirm', device, { profile_id: profileId,
            ...(this.isCartographer(device) ? { cartographer_revision: this.cartographerRevision(device) } : {}) })
    }

    async switchFirmwareRef() {
        const targetRef = this.selectedFirmwareRef
        const option = this.versionOptions.find((item) => item.value === targetRef)
        const label = option?.label ?? targetRef
        let comparisonText: string
        let expectedCurrent: string
        let expectedSelected: string
        try {
            const preview = await this.fetchApi<{ status?: string; message?: string; comparison?: { current: string; selected: string; removed: { count: number; commits: string[] }; added: { count: number; commits: string[] } } }>(
                '/machine/mcu-update-manager/compare_firmware_ref',
                { body: JSON.stringify({ firmware_ref: targetRef }), headers: { 'Content-Type': 'application/json' }, method: 'POST' }
            )
            if (!preview.comparison) throw new Error(preview.message || 'Could not compare the selected versions.')
            expectedCurrent = preview.comparison.current
            expectedSelected = preview.comparison.selected
            const describeChanges = (title: string, changes: { count: number; commits: string[] }) =>
                `${title} (${changes.count}):\n${changes.commits.join('\n') || 'None'}${changes.count > changes.commits.length ? '\n… additional commits not shown' : ''}`
            comparisonText = `${describeChanges('Changes removed', preview.comparison.removed)}\n\n${describeChanges('Changes added', preview.comparison.added)}`
        } catch (error) {
            this.errorMessage = this.formatError(error)
            return
        }
        const confirmed = await this.confirmAction(
            `Switch the Klipper/Kalico host to ${label}?\n\n${comparisonText}\n\nKlipper will stop and restart. This changes the host source and may require configuration changes or matching MCU firmware. Printing will remain unavailable until the printer is ready. Local untracked files are preserved; conflicting changes block the switch.\n\nA commit or tag is intentionally checked out as a detached HEAD. Returning to the local main branch does not automatically update it to the latest remote version.`,
            { title: 'Review host version change', fields: [{ label: 'Current commit', value: expectedCurrent }, { label: 'Target', value: label }, { label: 'Target commit', value: expectedSelected }] }
        )
        if (!confirmed) return

        this.openOperation('Klipper / Kalico host', 'host')
        this.busy = true
        this.busyAction = 'firmware:switch'
        this.errorMessage = ''
        let backgroundJobStarted = false

        try {
            const result = await this.fetchApi<{ job_id?: string; status?: string; message?: string }>(
                '/machine/mcu-update-manager/switch_firmware_ref',
                {
                    body: JSON.stringify({
                        firmware_ref: targetRef,
                        expected_current: expectedCurrent,
                        expected_selected: expectedSelected,
                    }),
                    headers: { 'Content-Type': 'application/json' },
                    method: 'POST',
                }
            )
            if (result.status === 'blocked')
                throw new Error(result.message || this.$t('Machine.McuUpdateManagerPanel.RequestFailed').toString())
            if (result.job_id) {
                backgroundJobStarted = true
                this.operationJobId = result.job_id
                this.startProgressRefresh()
                await this.refreshOperation()
                return
            }

            this.mcuToast('success',
                this.$t('Machine.McuUpdateManagerPanel.FirmwareVersionSwitched', { version: escapeToast(label) }).toString()
            )
            await this.refresh()
        } catch (error) {
            this.errorMessage = this.formatError(error)
            this.operationError = this.errorMessage
            this.operationRunning = false
        } finally {
            if (!backgroundJobStarted) {
                this.busy = false
                this.busyAction = ''
            }
        }
    }

    async runDeviceAction(action: 'build' | 'flash' | 'verify', device: McuUpdateManagerDevice) {
        await this.runRequest(action, device, { firmware_ref: this.selectedFirmwareRef })
    }

    async runRequest(
        action:
            | 'confirm'
            | 'build'
            | 'flash'
            | 'update_legacy'
            | 'verify'
            | 'cartographer_flash'
            | 'cartographer_usb_to_can'
            | 'cartographer_dfu_flash'
            | 'dfu_flash',
        device: McuUpdateManagerDevice,
        extra: Record<string, unknown> = {}
    ) {
        let backgroundJobStarted = false
        const tracksOperation = ['build', 'flash', 'update_legacy', 'dfu_flash', 'cartographer_flash', 'cartographer_dfu_flash', 'cartographer_usb_to_can'].includes(action)
        if (tracksOperation) this.openOperation(device.name || device.id, 'manager')
        this.busy = true
        this.busyAction = `${device.id}:${action}`
        this.errorMessage = ''

        try {
            const result = await this.fetchApi<{
                build?: { build_log?: string; error?: string; status?: string }
                flash?: { error?: string; flash_log?: string; status?: string }
                job_id?: string
                status?: string
            }>(`/machine/mcu-update-manager/${action}`, {
                body: JSON.stringify({
                    device_id: device.id,
                    ...extra,
                }),
                headers: { 'Content-Type': 'application/json' },
                method: 'POST',
            })
            if (result.status === 'cancelled') {
                this.operationRunning = false
                this.operationOpen = false
                return
            }
            if (result.job_id) {
                backgroundJobStarted = true
                if (action === 'dfu_flash' && extra.firmware_kind === 'katapult' && this.wizardProfileId === extra.profile_id) {
                    this.wizardKatapultJobId = result.job_id
                    this.wizardResumeJobId = result.job_id
                }
                if (tracksOperation) this.operationJobId = result.job_id
                this.startProgressRefresh()
                this.mcuToast('info',
                    this.$t('Machine.McuUpdateManagerPanel.ActionStarted', {
                        action: this.$t(`Machine.McuUpdateManagerPanel.${this.actionKey(action)}`),
                        name: escapeToast(device.name || device.id),
                    }).toString()
                )
                await this.refreshOperation()
                return
            }

            const operation = result.flash ?? result.build
            const operationStatus = operation?.status ?? result.status
            if (operationStatus === 'failed') {
                const logPath = result.flash?.flash_log ?? result.build?.build_log
                const log = logPath ? ` ${this.$t('Machine.McuUpdateManagerPanel.LogFile').toString()}: ${logPath}` : ''
                await this.refresh()
                throw new Error(
                    `${operation?.error ?? this.$t('Machine.McuUpdateManagerPanel.RequestFailed').toString()}.${log}`
                )
            }
            if (action === 'cartographer_usb_to_can' && result.status === 'awaiting_can_reconnect') {
                this.mcuToast('info', this.$t('Machine.McuUpdateManagerPanel.CartographerReconnectCan').toString())
            } else {
                this.mcuToast('success',
                    this.$t('Machine.McuUpdateManagerPanel.ActionStarted', {
                        action: this.$t(`Machine.McuUpdateManagerPanel.${this.actionKey(action)}`),
                        name: escapeToast(device.name || device.id),
                    }).toString()
                )
            }
            await this.refresh()
        } catch (error) {
            const message = this.formatError(error)
            await this.refresh()
            this.errorMessage = message
            if (tracksOperation) this.operationError = message
        } finally {
            if (!backgroundJobStarted) {
                if (tracksOperation) this.operationRunning = false
                this.busy = false
                this.busyAction = ''
                this.stopProgressRefresh()
            }
        }
    }

    startProgressRefresh() {
        this.stopProgressRefresh()
        this.progressRefreshTimer = window.setInterval(() => {
            this.refreshOperation()
        }, 2000)
    }

    async restoreCachedOperation() {
        this.restoringOperation = true
        try { await this.refreshOperation() } finally { this.restoringOperation = false }
        if (this.busy) this.startProgressRefresh()
    }

    refreshOperation(): Promise<void> {
        if (this.operationRefreshPromise) return this.operationRefreshPromise
        this.operationRefreshPromise = this.performOperationRefresh()
        return this.operationRefreshPromise
    }

    async performOperationRefresh() {
        try {
            const snapshot = await this.fetchApi<McuUpdateManagerOperationStatus>(
                '/machine/mcu-update-manager/operation'
            )
            const job = snapshot.job
            this.latestJob = job || null
            this.latestOperation = snapshot.operation || null
            if (!job && !this.operationKind && this.aldisRunId && this.aldisRunResult) {
                this.openOperation('Aldis', 'aldis')
                this.operationRunning = this.aldisRunning
                this.operationPhase = this.aldisRunning ? 'Updating' : 'Finished'
                this.operationError = this.aldisRunResult.outcome === 'failed' ? 'Aldis reported a failed update. See the per-device results and log.' : ''
            }
            this.operationRecoveryRequired = job?.status === 'interrupted'
            this.recoveryJobId = this.operationRecoveryRequired ? (job?.job_id || '') : ''
            const active = ['queued', 'running'].includes(job?.status ?? '')
            if (verifiedKatapultResult(job, { jobId: this.wizardKatapultJobId, profileId: this.wizardProfileId, target: this.wizardTarget }) && !this.wizardKatapultFlashed) {
                this.wizardKatapultFlashed = true
                this.continueWizardAfterKatapult()
            }

            if (job && (active || this.operationKind !== 'aldis') && ['switch_firmware_ref', 'legacy_update', 'build', 'flash', 'dfu_flash', 'cartographer_flash', 'cartographer_dfu_flash', 'cartographer_usb_to_can'].includes(job.action || '') && (active || !this.operationJobId || this.operationJobId === job.job_id)) {
                if (this.operationJobId !== job.job_id) {
                    this.openOperation(job.device_id || 'Klipper / Kalico host', 'manager')
                    this.operationJobId = job.job_id || ''
                }
                this.operationRunning = active
                this.operationPhase = job.phase || job.status || 'Preparing'
                this.operationError = job.error || ''
                if (job.action === 'switch_firmware_ref' && !active && isRecord(job.result)) {
                    const host = job.result.host
                    if (isRecord(host)) {
                        this.operationBuildLog = `Host version: ${host.version || 'unknown'}\nPrinter state: ${host.state || 'unknown'}\n${host.message || ''}`
                        if (host.state !== 'ready') this.operationWarning = 'Host version was verified, but the printer is not ready. Check the printer state before continuing.'
                    }
                }
                const op = snapshot.operation
                const isCurrent = !!op?.started_at && !!job.started_at && Date.parse(op.started_at) >= Date.parse(job.started_at)
                if (isCurrent && op?.log_tail) {
                    if (op.action === 'build_firmware') this.operationBuildLog = op.log_tail
                    else this.operationFlashLog = op.log_tail
                }
                if (isCurrent && op?.warning) this.operationWarning = op.warning
            }

            if (job?.device_id && snapshot.operation) {
                const device = this.devices.find((item) => item.id === job.device_id)
                if (device) this.$set(device, 'last_operation', snapshot.operation)
            }

            if (active && job) {
                this.busy = true
                this.busyAction = this.cachedBusyAction(job)
                const phases: Record<string, string> = { checking: 'Checking device', building: 'Compiling firmware', flashing: 'Flashing and verifying' }
                this.legacyUpdatePhase = job.action === 'legacy_update' ? (phases[job.phase || ''] || 'Preparing update') : ''
                return
            }

            if (this.busy && job?.completed_at) {
                this.busy = false
                this.busyAction = ''
                this.stopProgressRefresh()
                if (job.action === 'switch_firmware_ref') {
                    await this.mcuRefreshSoftwareVersions()
                }
                if (!this.refreshPromise) await this.refresh()
                if (job.status === 'failed' || job.status === 'interrupted' || job.status === 'blocked') {
                    this.errorMessage = job.error || this.$t('Machine.McuUpdateManagerPanel.RequestFailed').toString()
                } else if (isRecord(job.result) && typeof job.result.detected_serial === 'string') {
                    this.mcuToast('success',
                        this.$t('Machine.McuUpdateManagerPanel.UsbSerialDetected', {
                            serial: escapeToast(job.result.detected_serial),
                        }).toString()
                    )
                }
            }
        } catch (error) {
            // Older backends may not expose saved operations. Never hide a lost active job.
            if (!this.busy && error instanceof McuUpdateManagerApiError && error.status === 404) return
            this.errorMessage = this.formatError(error)
        } finally {
            this.operationRefreshPromise = null
        }
    }

    stopProgressRefresh() {
        if (this.progressRefreshTimer === null) return
        window.clearInterval(this.progressRefreshTimer)
        this.progressRefreshTimer = null
    }

    cachedBusyAction(job: McuUpdateManagerCachedJob): string {
        if (job.action === 'switch_firmware_ref') return 'firmware:switch'
        return job.device_id ? `${job.device_id}:${job.action ?? ''}` : `firmware:${job.action ?? ''}`
    }

    actionKey(action: string) {
        if (action === 'build') return 'Build'
        if (action === 'flash' || action === 'cartographer_flash' || action === 'update_legacy') return 'Flash'
        if (action === 'cartographer_usb_to_can') return 'CartographerUsbToCan'
        if (action === 'cartographer_dfu_flash') return 'CartographerDfuFlash'
        if (action === 'dfu_flash') return 'DfuFlash'
        if (action === 'confirm') return 'ConfirmProfile'

        return 'Verify'
    }

    async fetchApi<T>(path: string, init?: RequestInit, previewOnly = false): Promise<T> {
        if (init?.method?.toUpperCase() === 'POST') {
            const protocol = await this.fetchApi<{ api_version?: number }>('/machine/mcu-update-manager/protocol')
            if (protocol.api_version !== 2) throw new Error('Install matching mcu-update-manager UI and backend before making changes.')
            const body: unknown = JSON.parse(String(init.body || '{}'))
            if (!isRecord(body)) throw new Error('Invalid MCU request body.')
            init = { ...init, body: JSON.stringify({ ...body, protocol_version: 2 }) }
        }
        const response = await this.mcuFetch(path, init)
        const text = await response.text()
        let payload: unknown
        try {
            payload = text ? JSON.parse(text) : null
        } catch (error) {
            if (!response.ok) throw new McuUpdateManagerApiError(text || response.statusText, response.status)
            throw error
        }
        if (!response.ok) {
            const errorPayload = isRecord(payload) && isRecord(payload.error) ? payload.error : null
            const message = errorPayload?.message ?? (isRecord(payload) ? payload.message : null) ?? response.statusText
            const detail = !message || message === 'Unknown' ? JSON.stringify(payload) : message
            throw new McuUpdateManagerApiError(String(detail), response.status)
        }

        const result = isRecord(payload) && 'result' in payload ? payload.result : payload
        if (init?.method?.toUpperCase() === 'POST' && isRecord(result) && result.status === 'confirmation_required') {
            if (typeof result.confirmation_token !== 'string' || typeof result.summary !== 'string') {
                throw new Error('Backend returned an invalid flash confirmation plan.')
            }
            const body: unknown = JSON.parse(String(init.body || '{}'))
            if (!isRecord(body)) throw new Error('Invalid MCU request body.')
            if (body.confirmation_token) throw new Error('Backend did not accept the confirmed flash plan.')
            if (previewOnly) return result as T
            if (!await this.confirmAction(result.summary, this.requestReview(path, body))) return { status: 'cancelled' } as T
            return await this.fetchApi<T>(path, { ...init, body: JSON.stringify({ ...body, confirmation_token: result.confirmation_token }) })
        }
        return result as T
    }

    requestReview(path: string, body: Record<string, unknown>) {
        const action = path.split('/').pop() || 'operation'
        const device = this.devices.find(item => item.id === body.device_id)
        const titles: Record<string, string> = { dfu_flash: body.firmware_kind === 'katapult' ? 'Review bootloader installation' : 'Review initial application flash', flash: device?.artifact_history?.some(item => item.ref === body.firmware_ref) ? 'Review saved-image rollback' : 'Review firmware flash', cartographer_flash: 'Review Cartographer firmware', cartographer_dfu_flash: 'Review Cartographer DFU installation', cartographer_usb_to_can: 'Review Cartographer connection change', update_legacy: 'Review legacy firmware update' }
        const fields: Array<{ label: string; value: string }> = [{ label: 'Operation', value: action.replaceAll('_', ' ') }]
        const labels: Record<string, string> = { device_id: 'Device', profile_id: 'Hardware profile', firmware_kind: 'Firmware kind', firmware_ref: 'Firmware revision', firmware_version: 'Target version', communication: 'Connection', target_protocol: 'Target connection', probe_version: 'Probe generation', usb_bootloader: 'USB Katapult serial', flavour: 'Firmware variant', canbus_uuid: 'CAN UUID' }
        for (const [key, label] of Object.entries(labels)) if (typeof body[key] === 'string') fields.push({ label, value: body[key] as string })
        if (device) fields.push({ label: 'Installed firmware', value: device.firmware_version || 'Unknown' })
        if (body.firmware_kind === 'katapult' || body.firmware_kind === 'klipper') {
            const profile = this.status?.profile_catalog?.find(item => item.id === body.profile_id)
            const target = profile?.targets?.find(item => item.kind === body.firmware_kind && item.communication === body.communication)
            fields.push(...this.profileSettingsRows(target?.settings || profile?.settings?.[body.firmware_kind]))
        }
        fields.push({ label: 'Preflight', value: 'Review the server plan below. Identity, idle state, source and image checks are revalidated by the backend before execution.' })
        return { title: titles[action] || 'Review operation', fields }
    }

    formatError(error: unknown): string {
        if (typeof error === 'object' && error && 'message' in error) return String(error.message)
        if (typeof error === 'string') return error

        return this.$t('Machine.McuUpdateManagerPanel.RequestFailed').toString()
    }

    syncSelectedCartographerVersions() {
        for (const device of this.devices) {
            if (!this.isCartographer(device)) continue
            if (this.selectedCartographerFirmwareKeys[device.id]) continue

            const version =
                device.vendor_firmware?.selected?.version ?? device.vendor_firmware?.available_versions?.[0]?.version
            if (version) {
                const flavour = this.cartographerOptionHasFlavour(device, version, 'full') ? 'full' : 'lite'
                this.$set(
                    this.selectedCartographerFirmwareKeys,
                    device.id,
                    this.cartographerFirmwareKey(version, flavour)
                )
            }
        }
    }
}

function busyKey(value: string, deviceId: string, action: string): boolean {
    return value === `${deviceId}:${action}`
}

function escapeToast(value: string): string {
    const entities: Record<string, string> = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
    return value.replace(/[&<>"']/g, (character) => entities[character])
}
