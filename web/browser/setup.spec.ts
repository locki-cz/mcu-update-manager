import { expect, test, type Page } from '@playwright/test'
import type FirmwareController from '../src/services/FirmwareController'

async function fixture(page: Page) {
  await page.goto('/?demo=1#/add-device')
  await page.getByRole('textbox', { name: 'Manufacturer', exact: true }).waitFor()
  await page.evaluate(async () => {
    type VM = { $root: VM; $children: VM[]; $options: { name?: string } }
    const root = (document.querySelector('.v-application') as HTMLElement & { __vue__?: VM }).__vue__?.$root
    function find(vm: VM): InstanceType<typeof FirmwareController> | undefined { if (vm.$options.name === 'FirmwareController') return vm as unknown as InstanceType<typeof FirmwareController>; for (const child of vm.$children) { const result = find(child); if (result) return result } }
    const core = root && find(root)
    if (!core?.status) throw new Error('Demo controller missing')
    // Local scan fixture only. The transport remains a read-only demo.
    core.status.devices?.push({ id: 'dfu-test', transport: 'dfu', usb_device: { vid_pid: '0483:df11' } })
    core.wizardVendor = 'BigTreeTech'; core.wizardProfileId = 'mcu'; core.wizardTarget = 'katapult:usb'
    Object.defineProperty(core, 'printerIsPrinting', { get: () => false })
    core.scanForWizard = async () => { core.wizardScanned = true; core.wizardDeviceId = 'dfu-test' }
    await core.$nextTick(); core.wizardStage = 0
  })
}
test('stages preserve choices, require discovery and reset acknowledgement on Back', async ({ page }, testInfo) => {
  await fixture(page)
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Connection and firmware target', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Next', exact: true })).toBeDisabled()
  await expect(page.getByText('Use the BOOT procedure documented for this exact board revision.', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Scan for devices', exact: true }).click()
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Review configuration', exact: true })).toBeVisible()
  await expect(page.locator('main')).toContainText('PD0/PD1')
  await expect(page.getByRole('heading', { name: 'After flashing Katapult', exact: true })).toBeVisible()
  await expect(page.getByText('Wait until programming has finished.', { exact: false })).toBeVisible()
  await expect(page.getByText('Remove the BOOT jumper fitted for DFU, then reconnect the required interface.', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Build and flash', exact: true })).toBeDisabled()
  await page.getByRole('checkbox', { name: 'I verified the board revision, processor, connection and firmware settings' }).check({ force: true })
  await expect(page.getByRole('button', { name: 'Build and flash', exact: true })).toBeEnabled()
  await page.getByRole('button', { name: 'Back', exact: true }).click()
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await expect(page.getByRole('checkbox', { name: 'I verified the board revision, processor, connection and firmware settings' })).not.toBeChecked()
  await page.screenshot({ path: testInfo.outputPath('setup-review.png'), fullPage: true })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1)).toBe(true)
})
test('custom profile cancellation returns to the setup context', async ({ page }) => {
  await fixture(page)
  await page.getByRole('button', { name: 'Customize profile', exact: true }).click()
  await expect(page).toHaveURL(/#\/profiles\/new$/)
  await page.getByRole('button', { name: 'Cancel', exact: true }).click()
  await expect(page).toHaveURL(/#\/add-device$/)
  await expect(page.getByRole('textbox', { name: 'Board and revision', exact: true })).toHaveValue(/Manta/)
})
test('both themes and a reduced visual viewport keep wizard actions reachable', async ({ page }, testInfo) => {
  await fixture(page)
  for (const theme of ['dark', 'light']) {
    if (theme === 'light') {
      await page.getByRole('button', { name: 'Toggle dark theme', exact: true }).click()
    }
    await page.getByRole('textbox', { name: 'Board and revision', exact: true }).focus()
    const viewport = page.viewportSize()!
    await page.setViewportSize({ width: viewport.width, height: Math.min(viewport.height, 400) })
    const next = page.getByRole('button', { name: 'Next', exact: true }); await next.scrollIntoViewIfNeeded(); await expect(next).toBeInViewport()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1)).toBe(true)
    await page.screenshot({ path: testInfo.outputPath('setup-keyboard-' + theme + '.png') })
    await page.setViewportSize(viewport)
  }
})

test('keyboard navigation reaches content and changes stages without a modal', async ({ page }) => {
  await fixture(page)
  await page.getByRole('button', { name: 'Skip to content', exact: true }).focus()
  await page.keyboard.press('Enter')
  await expect(page.locator('main')).toBeFocused()
  await page.getByRole('button', { name: 'Next', exact: true }).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { name: 'Connection and firmware target', exact: true })).toBeVisible()
  await expect(page.locator('.v-dialog')).toHaveCount(0)
})
