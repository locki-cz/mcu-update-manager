import { cp, lstat, mkdir, readdir, readFile, rm, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const web = fileURLToPath(new URL('..', import.meta.url))
const repo = path.resolve(web, '..')
const target = path.join(repo, 'ui')
// Only this generated, explicitly named public output can be replaced.
if (path.dirname(target) !== repo || path.basename(target) !== 'ui') throw new Error('Invalid public output path')
try {
  if ((await lstat(target)).isSymbolicLink()) throw new Error('Refusing an aliased public output')
  const entries = await readdir(target)
  if (entries.length && !entries.includes('index.html')) throw new Error('Unexpected public output contents')
  await rm(target, { recursive: true })
} catch (error) { if (error.code !== 'ENOENT') throw error }
await mkdir(target)
await cp(path.join(web, 'dist'), target, { recursive: true })
await mkdir(path.join(target, 'licenses'))
for (const [name, license] of [
  ['vue', 'LICENSE'], ['vuetify', 'LICENSE.md'], ['vue-i18n', 'LICENSE'],
  ['vue-class-component', 'LICENSE'], ['vue-property-decorator', 'LICENSE'],
  ['@mdi/js', 'LICENSE'], ['@fontsource/roboto', 'LICENSE'],
]) {
  const notice = await readFile(path.join(web, 'node_modules', name, license), 'utf8')
  await writeFile(path.join(target, 'licenses', name.replace('/', '-') + '.txt'), notice.replaceAll('\r\n', '\n'))
}
console.log('Published only the standalone UI to ui/. Commit it with backend/profile changes for one Moonraker Git update.')
