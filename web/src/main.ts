import Vue from 'vue'
import Vuetify from 'vuetify'
import VueI18n from 'vue-i18n'
import '@fontsource/roboto/latin-400.css'
import '@fontsource/roboto/latin-500.css'
import '@fontsource/roboto/latin-700.css'
import '@fontsource/roboto/latin-ext-400.css'
import '@fontsource/roboto/latin-ext-500.css'
import '@fontsource/roboto/latin-ext-700.css'
import 'vuetify/dist/vuetify.min.css'
import './style.css'
import App from './App.vue'
import messages from './generated/messages.en.json'
import { connection } from './connection'

Vue.use(Vuetify)
Vue.use(VueI18n)
Vue.config.productionTip = false
let dark = true
try { dark = localStorage.getItem('mcu-manager-theme') !== 'light' } catch { /* Default theme. */ }
connection.start()
new Vue({ vuetify: new Vuetify({ icons: { iconfont: 'mdiSvg' }, theme: { dark, options: { customProperties: true },
  themes: { dark: { primary: '#2196f3', secondary: '#aeb5bd', success: '#69bf51', warning: '#ffac22', error: '#ef5350' } } } }),
  i18n: new VueI18n({ locale: 'en', fallbackLocale: 'en', messages: { en: messages } }), render: h => h(App) }).$mount('#app')
