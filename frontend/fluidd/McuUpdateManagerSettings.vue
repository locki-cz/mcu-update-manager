<template>
  <section>
    <v-subheader id="mcu-update-manager">MCU Update Manager</v-subheader>
    <mcu-update-manager-panel v-if="connected" :key="connectionKey" />
  </section>
</template>

<script lang="ts">
import { Component, Vue, Watch } from 'vue-property-decorator'
import McuUpdateManagerPanel from './McuUpdateManagerPanel.vue'
import messages from './messages.en.json'

@Component({ components: { McuUpdateManagerPanel } })
export default class McuUpdateManagerSettings extends Vue {
  get connected(): boolean { return this.$typedGetters['socket/getIsReady'] }
  get connectionKey(): string { return this.$typedState.config.apiUrl }
  beforeCreate() { this.$i18n.mergeLocaleMessage('en', messages) }
  @Watch('$i18n.locale', { immediate: true })
  applyMessages() { this.$i18n.mergeLocaleMessage(this.$i18n.locale, messages) }
}
</script>
