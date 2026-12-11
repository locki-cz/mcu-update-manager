import { Component, Vue } from 'vue-property-decorator'
import type { McuUpdateManagerStatus } from '../types/firmware'

@Component
export default class DeviceState extends Vue {
  status: McuUpdateManagerStatus | null = null
  selectedCartographerFirmwareKeys: Record<string, string> = {}
  selectedDfuTargetKeys: Record<string, string> = {}
  selectedHardwareProfileIds: Record<string, string> = {}
  selectedCartographerRevisions: Record<string, string> = {}
  selectedArtifactRefs: Record<string, string> = {}
}
