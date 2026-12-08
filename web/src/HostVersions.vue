<template>
  <section class="host-versions">
    <dl class="host-summary"><div><dt>Running host</dt><dd>{{ state.app }} {{ state.hostVersion || 'Unavailable' }}</dd></div><div><dt>Source checkout</dt><dd>{{ source?.version || current?.label || 'Unavailable' }}</dd></div><div><dt>Branch</dt><dd>{{ source?.branch || 'Pinned revision' }}</dd></div></dl>
    <v-alert v-if="source?.tracked_dirty" dense text type="warning">Tracked source files have local changes.</v-alert>
    <div class="host-toolbar"><v-tabs v-model="tab" background-color="transparent" height="42"><v-tab>Recent commits</v-tab><v-tab>Releases</v-tab><v-tab>Branches</v-tab></v-tabs><v-text-field v-model="search" label="Search versions or changes" :prepend-inner-icon="icons.search" outlined dense hide-details clearable /><v-btn icon title="Refresh repository versions" aria-label="Refresh repository versions" :loading="engine.loading" :disabled="busy || blocked" @click="engine.refresh(true)"><v-icon>{{ icons.refresh }}</v-icon></v-btn></div>
    <div class="host-version-layout">
      <div class="revision-list"><button v-for="option in visible" :key="option.value" class="revision-row" :class="{ selected: selected?.value === option.value }" :aria-pressed="selected?.value === option.value" @click="select(option)"><v-icon size="20">{{ option.kind === 'branch' ? icons.branch : icons.commit }}</v-icon><div><strong>{{ title(option) }}</strong><span v-if="option.subject">{{ option.subject }}</span><small v-if="option.kind === 'commit'">{{ option.value.slice(0, 12) }}</small></div><span v-if="isCheckout(option)" class="good revision-current">Checked out</span></button><div v-if="!visible.length" class="empty-state">{{ engine.loading ? 'Loading versions' : 'No matching revisions' }}</div></div>
      <aside class="inspector host-version-inspector"><template v-if="selected"><h2>{{ title(selected) }}</h2><p v-if="selected.subject" class="commit-message">{{ selected.subject }}</p><dl class="details"><dt>Type</dt><dd>{{ selected.kind }}</dd><dt>Revision</dt><dd class="commit-sha">{{ selected.kind === 'commit' ? selected.value : comparison?.selected || selected.ref || selected.value }}</dd></dl><a v-if="selectedLink" :href="selectedLink" target="_blank" rel="noopener noreferrer" class="source-link">Open commit<v-icon small>{{ icons.external }}</v-icon></a><v-btn outlined color="primary" class="mt-5" :disabled="blocked || busy || selected.kind === 'current' || selected.available === false" @click="reviewChange"><v-icon left small>{{ icons.branch }}</v-icon>Review version change</v-btn><v-btn small text color="primary" class="mt-3" :loading="comparing" :disabled="!state.connected || busy || comparing || selected.kind === 'current'" @click="compare">Compare changes</v-btn></template><p v-else class="muted">No source revisions available.</p></aside>
    </div>
    <v-alert v-if="error" dense text type="error" class="mt-4">{{ error }}</v-alert>
    <section v-if="comparison" class="commit-comparison"><header><h2>Changes against current checkout</h2><span class="muted">{{ comparison.current.slice(0, 12) }} → {{ comparison.selected.slice(0, 12) }}</span></header><div class="comparison-columns"><section><h3>Removed ({{ comparison.removed.count }})</h3><ul v-if="comparison.removed.commits.length"><li v-for="(line, index) in comparison.removed.commits" :key="index">{{ line }}</li></ul><p v-else class="muted">None</p><p v-if="comparison.removed.count > comparison.removed.commits.length" class="muted">Additional commits not shown.</p></section><section><h3>Added ({{ comparison.added.count }})</h3><ul v-if="comparison.added.commits.length"><li v-for="(line, index) in comparison.added.commits" :key="index">{{ line }}</li></ul><p v-else class="muted">None</p><p v-if="comparison.added.count > comparison.added.commits.length" class="muted">Additional commits not shown.</p></section></div></section>
  </section>
</template>

<script lang="ts">
import { Component, Prop, Vue, Watch } from 'vue-property-decorator'
import McuEngine from './generated/McuUpdateManagerPanel.vue'
import { mdiSourceBranch, mdiSourceCommit, mdiMagnify, mdiRefresh, mdiOpenInNew } from '@mdi/js'
import { connection } from './connection'
import { commitLink, comparisonResult, filterVersions, versionTitle, type HostVersion, type RevisionComparison } from './host-versions'

@Component
export default class HostVersions extends Vue {
  @Prop({ required: true }) readonly engine!: InstanceType<typeof McuEngine>
  state = connection.state
  icons = { branch: mdiSourceBranch, commit: mdiSourceCommit, search: mdiMagnify, refresh: mdiRefresh, external: mdiOpenInNew }
  tab = 0
  search = ''
  selectedRef = ''
  comparison: RevisionComparison | null = null
  comparing = false
  error = ''
  private requestId = 0
  get options(): HostVersion[] { return this.engine.versionOptions }
  get visible(): HostVersion[] { return filterVersions(this.options, this.tab, this.search || '') }
  get current(): HostVersion | undefined { return this.options.find(option => option.kind === 'current') }
  get selected(): HostVersion | undefined { return this.selectedRef ? this.options.find(option => option.value === this.selectedRef) : this.current }
  get source() { const repositories = this.engine.status?.firmware_source?.repositories; return repositories?.sources?.find(source => source.name === repositories.active_source) }
  get sourceHead(): string { return this.source?.full_head || this.current?.ref || '' }
  get busy(): boolean { return this.engine.busy || this.engine.aldisRunning }
  get blocked(): boolean { return connection.blocked || this.state.protocol !== 2 || !this.state.worker }
  get selectedLink(): string | undefined { return commitLink(this.source?.remote, this.selected?.kind === 'commit' ? this.selected.value : this.comparison?.selected) }
  title(option: HostVersion): string { return versionTitle(option) }
  isCheckout(option: HostVersion): boolean { return /^[a-f0-9]{12,40}$/i.test(option.value) && this.sourceHead.startsWith(option.value) }
  select(option: HostVersion) { this.selectedRef = option.value; this.resetComparison(); void this.compare() }
  resetComparison() { this.requestId++; this.comparison = null; this.comparing = false; this.error = '' }
  async compare() {
    const option = this.selected
    if (!option || option.kind === 'current' || this.busy || !this.state.connected || this.state.protocol !== 2) return
    const id = ++this.requestId
    const ref = option.value
    this.comparing = true
    this.error = ''
    try {
      const result = await connection.json<{ comparison?: unknown; message?: string }>('/machine/mcu-update-manager/compare_firmware_ref', {
        method: 'POST', body: JSON.stringify({ firmware_ref: ref, protocol_version: 2 }),
      })
      if (id !== this.requestId || this.selected?.value !== ref) return
      if (!result.comparison) throw new Error(result.message || 'Revision comparison unavailable')
      this.comparison = comparisonResult(result.comparison)
    } catch (error) { if (id === this.requestId) this.error = error instanceof Error ? error.message : 'Revision comparison unavailable' }
    finally { if (id === this.requestId) this.comparing = false }
  }
  async reviewChange() {
    if (this.blocked || this.busy || !this.selected || this.selected.kind === 'current') return
    this.engine.selectedFirmwareRef = this.selected.value
    await this.engine.switchFirmwareRef()
  }
  beforeDestroy() { this.requestId++ }
  @Watch('sourceHead') onSourceChanged() { this.resetComparison() }
  @Watch('state.hostVersion') onHostChanged() { this.resetComparison() }
}
</script>
