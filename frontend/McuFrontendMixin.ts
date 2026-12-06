import Vue from 'vue'
import { Component, Mixins } from 'vue-property-decorator'
import BaseMixin from '@/components/mixins/base'

@Component
export default class McuFrontendMixin extends Mixins(BaseMixin) {
    get nativeFirmwareUpdates(): boolean { return false }

    mcuToast(kind: 'success' | 'info', message: string): void {
        this.$toast[kind](message)
    }

    mcuFetch(path: string, init?: RequestInit): Promise<Response> {
        return fetch(`${this.apiUrl}${path}`, init)
    }

    mcuListAgents() {
        return Vue.$socket.emitAndWait('server.extensions.list')
    }

    mcuAgentRequest(params: { agent: string; method: string; arguments: Record<string, unknown> | null }): Promise<unknown> {
        return Vue.$socket.emitAndWait('server.extensions.request', params)
    }

    async mcuRefreshSoftwareVersions(): Promise<void> {
        this.$socket.emit('machine.update.status', { refresh: true }, { action: 'server/updateManager/onUpdateStatus', loading: 'loadingBtnSyncUpdateManager' })
    }
}
