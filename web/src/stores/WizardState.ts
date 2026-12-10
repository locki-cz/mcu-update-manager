import { Component, Vue } from 'vue-property-decorator'

export const setupSteps = ['Hardware identification', 'Firmware target', 'Connect and detect', 'Review configuration'] as const

@Component
export default class WizardState extends Vue {
  setupOpen = false
  wizardVendor = ''
  wizardProfileId = ''
  wizardDeviceId = ''
  wizardPreferredDeviceId = ''
  wizardTarget = ''
  wizardConfirmed = false
  wizardScanned = false
  wizardKatapultJobId = ''
  wizardKatapultFlashed = false
  wizardUsbSerial = ''
  wizardStage = 0
  wizardSteps = setupSteps
  wizardResumeJobId = ''
  wizardResumeNotice = ''
  wizardApplicationMode = false

  previousWizardStage() { this.wizardConfirmed = false; this.wizardStage = Math.max(0, this.wizardStage - 1) }
}
