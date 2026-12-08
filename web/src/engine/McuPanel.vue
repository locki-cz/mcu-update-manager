<template>
  <div v-if="workspace" class="mcu-engine-root"><slot /></div>
  <v-card v-else class="mcu-dialog-panel">
    <v-card-title class="mcu-dialog-title"><v-icon v-if="icon" left>{{ icon }}</v-icon><span>{{ title }}</span><v-spacer /><slot name="buttons" /></v-card-title>
    <slot />
  </v-card>
</template>
<script lang="ts">
import Vue from 'vue'
export default Vue.extend({
  inheritAttrs: false,
  props: {
    workspace: { type: Boolean, default: false },
    title: { type: String, default: '' },
    icon: { type: String, default: '' },
  },
})
</script>
