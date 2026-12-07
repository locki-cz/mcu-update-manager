import { defineConfig } from 'vitest/config'
import vue from '@pedrolamas/plugin-vue2'

export default defineConfig({
  base: './',
  plugins: [vue()],
  oxc: { decorator: { legacy: true } },
  server: { port: 5190 },
  build: { target: 'es2022' },
  test: { environment: 'node', include: ['src/**/*.spec.ts'] },
})
