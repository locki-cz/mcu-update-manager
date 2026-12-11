import { expect, test } from '@playwright/test'
import type FirmwareController from '../src/services/FirmwareController'

test('Devices groups actions and opens setup inline without an extra navigation entry', async ({ page }, testInfo) => {
  await page.goto('/?demo=1#/devices')
  const actions = page.getByRole('group', { name: 'Device actions' })
  await expect(actions.getByRole('button')).toHaveCount(3)
  await expect(actions.getByRole('button', { name: 'Scan', exact: true }).locator('.v-icon')).toBeVisible()
  await expect(actions.getByRole('button', { name: 'Update all eligible MCU', exact: true })).toBeVisible()
  await expect(page.locator('nav a[href="#/add-device"]')).toHaveCount(0)
  await actions.getByRole('button', { name: 'Add device', exact: true }).click()
  await expect(page).toHaveURL(/#\/add-device$/)
  await expect(page.getByRole('heading', { name: 'Devices', exact: true })).toBeVisible()
  await expect(page.getByRole('region', { name: 'Add device setup' })).toBeVisible()
  await expect(page.locator('.device-row').first()).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1)).toBe(true)
  await page.screenshot({ path: testInfo.outputPath('devices-inline-setup.png'), fullPage: true, animations: 'disabled' })
  await actions.getByRole('button', { name: 'Close setup', exact: true }).click()
  await expect(page).toHaveURL(/#\/devices$/)
  await expect(page.getByRole('region', { name: 'Add device setup' })).toHaveCount(0)
})

test('manual scan shows one radar animation and progress strip until discovery finishes', async ({ page }, testInfo) => {
  await page.goto('/?demo=1#/devices')
  await page.locator('.device-row').first().waitFor()
  await page.evaluate(() => {
    type VM = { $root: VM; $children: VM[]; $options: { name?: string }; $parent?: VM; workspace?: object; $forceUpdate(): void }
    const root = (document.querySelector('.v-application') as HTMLElement & { __vue__?: VM }).__vue__?.$root
    const queue = root ? [root] : []
    while (queue.length) {
      const current = queue.shift()!
      if (current.$options.name === 'FirmwareController') {
        const core = current as unknown as InstanceType<typeof FirmwareController>
        Object.defineProperty(core, 'printerIsPrinting', { get: () => false })
        Object.defineProperty(current.$parent, 'blocked', { get: () => false })
        core.refresh = () => new Promise<void>(resolve => { (window as unknown as { finishScan: () => void }).finishScan = resolve })
      }
      queue.push(...current.$children)
    }
    root?.$forceUpdate()
  })
  // The fake discovery promise never contacts a printer and cannot queue a write.
  await page.evaluate(() => {
    const element = document.querySelector('.inventory') as HTMLElement & { __vue__?: { $forceUpdate(): void } }
    element.__vue__?.$forceUpdate()
  })
  const scan = page.getByRole('group', { name: 'Device actions' }).getByRole('button', { name: 'Scan', exact: true })
  await scan.click()
  await expect(scan).toHaveAttribute('aria-busy', 'true')
  await expect(scan).toBeDisabled()
  await expect(scan.locator('.scan-spin')).toBeVisible()
  await expect(page.locator('.discovery-progress')).toHaveCount(1)
  await expect(page.getByLabel('Device discovery in progress')).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('devices-scanning.png'), fullPage: true, animations: 'disabled' })
  await page.evaluate(() => (window as unknown as { finishScan: () => void }).finishScan())
  await expect(scan).toHaveAttribute('aria-busy', 'false')
  await expect(scan).toBeEnabled()
  await expect(page.locator('.discovery-progress')).toHaveCount(0)
  await page.getByRole('group', { name: 'Device actions' }).getByRole('button', { name: 'Add device', exact: true }).click()
  await scan.click()
  await expect(page.locator('.discovery-progress')).toHaveCount(1)
  await page.evaluate(() => (window as unknown as { finishScan: () => void }).finishScan())
  await expect(page.locator('.discovery-progress')).toHaveCount(0)
})
