import { expect, test, type Page } from '@playwright/test'

async function openDialog(page: Page, dialog: string, running = false) {
  await page.goto('/?demo=1')
  await page.locator('.device-row').first().waitFor()
  await page.evaluate(({ name, running }) => {
    type VM = { $root: VM; $children: VM[]; $options: { name?: string }; [key: string]: unknown }
    const root = (document.querySelector('.v-application') as HTMLElement & { __vue__?: VM }).__vue__?.$root
    function find(vm: VM): VM | undefined {
      if (vm.$options.name === 'McuUpdateManagerPanel') return vm
      for (const child of vm.$children) { const result = find(child); if (result) return result }
    }
    const engine = root && find(root)
    if (!engine) throw new Error('Shared firmware engine not found')
    // Populate local dialog state only. Never invoke an update/flash action.
    engine.confirmationMessage = 'Firmware will be built and flashed for ebb.\n\n' +
      Array.from({ length: 60 }, (_, i) => `Setting ${i}: ${'0123456789abcdef'.repeat(4)}`).join('\n')
    engine.singleUpdateDeviceName = 'ebb'
    engine.singleUpdateTarget = 'v2026.12.00-0-g122c70c8'
    engine.singleUpdateProfileName = 'BigTreeTech EBB36 Gen2'
    engine.singleUpdateSettings = Array.from({ length: 60 }, (_, i) => ({ label: `Setting ${i}`, value: 'Confirmed hardware value' }))
    engine.pendingUpdateNames = Array.from({ length: 80 }, (_, i) => `mcu_${i}`)
    engine.operationDialogBuildLog = Array.from({ length: 100 }, (_, i) => `Build output line ${i}`).join('\n')
    engine.operationDialogRunning = running
    engine.busy = running
    if (name === 'deviceWizard') {
      engine.wizardVendor = 'BigTreeTech'
      engine.wizardProfileId = 'mcu'
      engine.wizardTarget = 'katapult:usb'
    }
    engine[name] = true
  }, { name: dialog, running })
  const active = page.locator('.v-dialog--active')
  await expect(active).toHaveCount(1)
  const panel = active.locator(':scope > .v-card')
  await expect(panel).toBeVisible()
  const viewport = page.viewportSize()!
  const minWidth = viewport.width >= 1000 ? 500 : viewport.width >= 700 ? 450 : Math.min(280, viewport.width - 60)
  await expect.poll(async () => (await panel.boundingBox())?.width || 0).toBeGreaterThan(minWidth)
  await expect.poll(async () => {
    const box = await panel.boundingBox()
    return !!box && box.x >= 0 && box.y >= 0 && box.x + box.width <= viewport.width + 1 && box.y + box.height <= viewport.height + 1
  }).toBe(true)
  const footer = panel.locator(':scope > .v-card__actions')
  await expect(footer).toBeVisible()
  const box = (await footer.boundingBox())!
  expect(box.y + box.height).toBeLessThanOrEqual(viewport.height + 1)
  expect(await panel.evaluate(element => element.scrollWidth <= element.clientWidth + 1)).toBe(true)
  return { active, panel, footer }
}

for (const running of [true, false]) {
  test(`operation output has one visible location while ${running ? 'running' : 'finished'}`, async ({ page }, testInfo) => {
    const { active, footer } = await openDialog(page, 'operationDialog', running)
    const strip = page.locator('.activity-strip')
    await expect(strip).toBeHidden()
    await expect(active).toContainText('Build output line 99')
    await page.screenshot({ path: testInfo.outputPath('progress-dialog.png'), animations: 'disabled' })
    await footer.getByRole('button', { name: running ? 'Hide' : 'Close', exact: true }).click()
    await expect(active).toHaveCount(0)
    await expect(strip).toBeVisible()
    await expect(strip).toContainText(running ? 'Operation in progress' : 'Last operation')
    await expect(strip.locator('pre')).toContainText('Build output line 99')
    await expect.poll(() => strip.locator('pre').evaluate(element =>
      element.scrollHeight - element.clientHeight - element.scrollTop)).toBeLessThanOrEqual(1)
  })
}

test('long firmware confirmation stays wide, scrolls and preserves risk acknowledgement', async ({ page }, testInfo) => {
  const mutations: string[] = []
  page.on('request', request => { if (request.method() !== 'GET' && request.url().includes('/machine/')) mutations.push(request.url()) })
  const { active, panel, footer } = await openDialog(page, 'confirmationDialog')
  const proceed = footer.getByRole('button', { name: 'Continue', exact: true })
  await expect(proceed).toBeDisabled()
  const body = panel.locator(':scope > .v-card__text')
  expect(await body.evaluate(element => element.scrollHeight > element.clientHeight)).toBe(true)
  await active.getByText('I understand the risks', { exact: true }).click()
  await expect(active.getByRole('checkbox', { name: 'I understand the risks', exact: true })).toBeChecked()
  await expect(proceed).toBeEnabled()
  await page.screenshot({ path: testInfo.outputPath('confirmation.png') })
  await footer.getByRole('button', { name: 'Abort', exact: true }).click()
  await expect(active).toHaveCount(0)
  expect(mutations).toEqual([])
})

for (const [dialog, cancel] of [
  ['singleUpdateDialog', 'Abort'], ['updateAllDialog', 'Abort'], ['operationDialog', 'Close'],
  ['deviceWizard', 'Cancel setup'], ['customProfileDialog', 'Cancel'],
]) {
  test(`${dialog} keeps its actions inside the viewport`, async ({ page }, testInfo) => {
    const { active, footer } = await openDialog(page, dialog)
    if (dialog === 'deviceWizard') {
      await expect(active).toContainText('Klipper / Kalico settings (for the next step)')
      await expect(active).toContainText('PD0/PD1')
    }
    await page.screenshot({ path: testInfo.outputPath('dialog.png'), animations: 'disabled' })
    await footer.getByRole('button', { name: cancel, exact: true }).click()
    await expect(active).toHaveCount(0)
  })
}
