import { expect, test, type Page } from '@playwright/test'
import type McuEngine from '../src/services/FirmwareController'

async function openProbe(page: Page, transport: string) {
  await page.goto('/?demo=1#/devices')
  await page.locator('.device-row').first().waitFor()
  await page.evaluate(mode => {
    type VM = { $root: VM; $children: VM[]; $options: { name?: string } }
    const root = (document.querySelector('.v-application') as HTMLElement & { __vue__?: VM }).__vue__?.$root
    const queue = root ? [root] : []
    let engine: InstanceType<typeof McuEngine> | undefined
    while (queue.length) {
      const current = queue.shift()!
      if (current.$options.name === 'FirmwareController') { engine = current as unknown as typeof engine; break }
      queue.push(...current.$children)
    }
    const device = engine?.devices.find(row => row.id === 'cartographer')
    if (!device) throw new Error('Demo probe not found')
    device.transport = mode
    device.serial = '/dev/serial/by-id/usb-Cartographer_demo-if00'
    device.vendor_firmware = { ...device.vendor_firmware, status: 'ok', probe_version: 'v4',
      dfu_available_versions: { USB: [{ version: '6.3.0' }], CAN: [{ version: '6.3.0' }] } }
    device.actions = { ...device.actions, vendor_flash_ready: true, cartographer_usb_update_ready: true,
      cartographer_can_to_usb_ready: true, cartographer_usb_to_can_ready: true,
      cartographer_usb_to_can_flash_ready: true, cartographer_dfu_usb_ready: true, cartographer_dfu_can_ready: true }
    if (mode === 'pending_can') device.workflow = { conversion_id: 'demo', status: 'can_uuid_detected' }
  }, transport)
  await page.locator('.device-row').filter({ hasText: 'cartographer' }).click()
  await page.getByRole('link', { name: 'firmware', exact: true }).click()
  return page.locator('.cartographer-controls')
}

for (const [mode, actions] of [
  ['can', ['Update CAN firmware', 'CAN → USB']],
  ['usb', ['Update USB firmware', 'USB → CAN']],
  ['pending_can', ['Flash CAN after reconnect']],
  ['dfu', ['DFU → USB 6.3.0', 'DFU → CAN 6.3.0']],
] as const) {
  test(`Cartographer ${mode} exposes the legacy actions without allowing demo writes`, async ({ page }, testInfo) => {
    const controls = await openProbe(page, mode)
    await expect(controls).toBeVisible()
    await expect(controls.locator('.cartographer-hardware')).toContainText('V4')
    await expect(controls.locator('.cartographer-hardware')).toContainText('ADXL345')
    await expect(controls.locator('.cartographer-hardware')).toContainText('6.2.0')
    for (const action of actions) {
      const button = controls.getByRole('button', { name: action, exact: true })
      await expect(button).toBeVisible()
      await expect(button).toBeDisabled()
    }
    await expect(page.getByText('Saved firmware images', { exact: true })).toHaveCount(0)
    expect(await controls.evaluate(element => element.scrollWidth <= element.clientWidth + 1)).toBe(true)
    await page.screenshot({ path: testInfo.outputPath('cartographer-controls.png'), animations: 'disabled' })
  })
}

test('Cartographer versions are immediately available, including older and Lite firmware', async ({ page }) => {
  const controls = await openProbe(page, 'can')
  await controls.locator('.v-select').click()
  await page.getByRole('option', { name: 'Cartographer v4 6.3.0 Lite', exact: true }).click()
  await expect(controls.locator('.v-select__selection')).toHaveText('Cartographer v4 6.3.0 Lite')
  await controls.locator('.v-select').click()
  await page.getByRole('option', { name: 'Cartographer v4 6.2.0', exact: true }).click()
  await expect(controls.locator('.v-select__selection')).toHaveText('Cartographer v4 6.2.0')
  await expect(controls.getByRole('button', { name: 'Update CAN firmware', exact: true })).toBeDisabled()
})
