import { copyFile, mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const root = fileURLToPath(new URL('..', import.meta.url))
const target = path.join(root, 'src/generated')
await mkdir(target, { recursive: true })
for (const name of ['McuUpdateManagerPanel.vue', 'mcu-helpers.ts']) {
  await copyFile(path.join(root, '../frontend', name), path.join(target, name))
}
for (const name of ['McuFrontendMixin.ts', 'McuPanel.vue']) {
  await copyFile(path.join(root, 'src/engine', name), path.join(target, name))
}
await copyFile(path.join(root, '../frontend/fluidd/messages.en.json'), path.join(target, 'messages.en.json'))
