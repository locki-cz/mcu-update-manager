<template>
<section><div data-workflow-body><v-form @submit.prevent="workspace.signIn"><v-text-field v-model="workspace.username" label="Username" autocomplete="username" outlined dense /><v-text-field v-model="workspace.password" label="Password" type="password" autocomplete="current-password" outlined dense /><v-alert v-if="workspace.loginError" dense text type="error">{{ workspace.loginError }}</v-alert><v-btn type="submit" block color="primary" :loading="workspace.loggingIn" :disabled="!workspace.username || !workspace.password">Sign in</v-btn></v-form></div></section>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import WorkspaceStore from '../stores/WorkspaceStore'
import CartographerControls from '../CartographerControls.vue'
@Component({ components: { CartographerControls } })
export default class LoginView extends Vue {
  @Prop({ required: true }) readonly workspace!: InstanceType<typeof WorkspaceStore>
}
</script>
