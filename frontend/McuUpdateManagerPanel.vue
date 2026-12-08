<template>
    <panel
        :workspace="workspace"
        :title="$t('Machine.McuUpdateManagerPanel.Title')"
        :icon="mdiChip"
        card-class="machine-mcu-update-manager-panel"
        :collapsible="true">
        <template #buttons>
            <v-switch v-model="advancedMode" dense hide-details class="mt-0 mr-2" label="Advanced" />
            <v-tooltip top>
                <template #activator="{ on, attrs }">
                    <v-btn
                        icon
                        tile
                        color="primary"
                        :ripple="true"
                        :loading="loading"
                        :disabled="printerIsPrinting"
                        v-bind="attrs"
                        @click="refresh(true)"
                        v-on="on">
                        <v-icon>{{ mdiRadar }}</v-icon>
                    </v-btn>
                </template>
                <span>{{ $t('Machine.McuUpdateManagerPanel.Refresh') }}</span>
            </v-tooltip>
        </template>

        <v-card-text v-if="!workspace" class="px-0 py-0 mcu-update-manager-list">
            <v-row v-if="errorMessage" class="mt-0 mb-0">
                <v-col class="px-6">
                    <v-alert class="mb-0" dense text type="error" border="left">
                        {{ errorMessage }}
                    </v-alert>
                </v-col>
            </v-row>


            <v-row v-if="status && advancedMode" class="mt-0 mb-0 px-3 pt-3">
                <v-col cols="12" sm="7" class="py-0">
                    <div class="d-flex align-center">
                        <v-select
                            v-model="selectedFirmwareRef"
                            dense
                            outlined
                            hide-details
                            :items="groupedVersionOptions"
                            item-text="label"
                            item-value="value"
                            :label="$t('Machine.McuUpdateManagerPanel.FirmwareVersion')"
                            :disabled="busy || !versionOptions.length" />
                        <v-tooltip top>
                            <template #activator="{ on, attrs }">
                                <v-btn
                                    icon
                                    class="ml-2"
                                    color="primary"
                                    :loading="busyAction === 'firmware:switch'"
                                    :disabled="busy || !canSwitchFirmwareRef"
                                    v-bind="attrs"
                                    @click="switchFirmwareRef"
                                    v-on="on">
                                    <v-icon>{{ mdiSourceBranch }}</v-icon>
                                </v-btn>
                            </template>
                            <span>{{ $t('Machine.McuUpdateManagerPanel.SwitchFirmwareVersion') }}</span>
                        </v-tooltip>
                    </div>
                </v-col>
                <v-col cols="12" sm="5" class="py-0 pt-2 pt-sm-0">
                    <v-alert v-if="updateAvailable" dense text border="left" class="mb-0" type="info">
                        {{ firmwareSummary }}
                    </v-alert>
                </v-col>
            </v-row>

            <v-row v-if="loading" class="mt-3 mb-0 px-6">
                <v-col class="pa-0">
                    <div class="d-flex align-center text--secondary mb-1">
                        <v-icon small color="info" class="mr-2">{{ mdiRadar }}</v-icon>
                        {{ scanPhaseLabel }}
                    </div>
                    <v-progress-linear indeterminate color="info" height="3" />
                </v-col>
            </v-row>

            <div v-if="status && advancedMode" class="px-6 pt-3 pb-2 d-flex flex-wrap align-center">
                <v-btn small outlined color="primary" class="mr-2 mb-2" :disabled="busy || printerIsPrinting" @click="openDeviceWizard()">
                    <v-icon small left>{{ mdiPlus }}</v-icon>
                    Add device
                </v-btn>
                <v-btn small outlined color="primary" class="mr-2 mb-2" :disabled="busy" @click="openCustomProfile()">
                    <v-icon small left>{{ mdiPlus }}</v-icon>
                    Add custom hardware profile
                </v-btn>
                <v-chip v-if="detectedDfuCount" small label outlined color="warning" class="mr-2 mb-2">
                    DFU detected: {{ detectedDfuCount }}
                </v-chip>
                <v-chip v-if="detectedBootselCount" small label outlined color="warning" class="mr-2 mb-2">
                    BOOTSEL detected: {{ detectedBootselCount }}
                </v-chip>
                <v-chip v-if="wizardKatapultNodes.length" small label outlined color="warning" class="mr-2 mb-2">
                    CAN Katapult detected: {{ wizardKatapultNodes.length }}
                </v-chip>
                <span class="text--secondary caption ml-auto mb-2">{{ lastScanText }}</span>
            </div>
            <div v-if="status && aldisMessage" class="px-6 pb-2 text--secondary">{{ aldisMessage }}</div>

            <template v-if="devices.length">
                <template v-for="(device, index) in devices">
                    <v-divider v-if="index || (status && advancedMode)" :key="`divider-${device.id}`" class="mt-3 mb-0" />
                    <v-row :key="device.id" class="py-2">
                        <v-col class="pl-6 pr-3">
                            <div class="d-flex align-center flex-wrap">
                                <strong>{{ device.name || device.mcu_section || device.id }}</strong>
                                <v-chip v-if="advancedMode"
                                    x-small
                                    label
                                    outlined
                                    class="ml-2 text-uppercase"
                                    :color="transportColor(device.transport)">
                                    {{ device.transport || 'unknown' }}
                                </v-chip>
                                <v-chip v-if="advancedMode"
                                    x-small
                                    label
                                    outlined
                                    class="ml-1 text-uppercase"
                                    :color="device.confirmation_status === 'confirmed' ? 'green' : 'orange'">
                                    {{ confirmationLabel(device) }}
                                </v-chip>
                                <v-chip v-if="advancedMode"
                                    x-small
                                    label
                                    outlined
                                    class="ml-1 text-uppercase"
                                    :color="device.config_source ? 'success' : 'grey'">
                                    {{
                                        device.config_source
                                            ? $t('Machine.McuUpdateManagerPanel.Configured')
                                            : $t('Machine.McuUpdateManagerPanel.NotConfigured')
                                    }}
                                </v-chip>
                                <v-chip v-if="advancedMode && !isCartographer(device) && selectedCatalogProfile(device)?.verification?.ready === false"
                                    x-small label outlined color="warning" class="ml-1 text-uppercase">
                                    Build settings required
                                </v-chip>
                            </div>
                            <div v-if="advancedMode" class="text--disabled mt-1">
                                {{ device.detected_chip || $t('Machine.McuUpdateManagerPanel.UnknownChip') }}
                                <template v-if="deviceProfileName(device)">
                                    &middot; {{ deviceProfileName(device) }}
                                </template>
                            </div>
                            <div v-if="advancedMode" class="text--disabled">
                                {{ device.firmware_version || $t('Machine.McuUpdateManagerPanel.UnknownVersion') }}
                            </div>
                            <div v-if="!advancedMode" class="text--secondary mt-1">{{ basicHardwareName(device) }} · {{ basicVersionText(device) }}</div>
                            <v-btn v-if="advancedMode && isDfuDevice(device)" small text color="primary" @click="openDeviceWizard(device.id)"><v-icon small left>{{ mdiPlus }}</v-icon>Set up device</v-btn>
                            <div v-if="device.config_source && !device.runtime_app" class="warning--text caption">Configured · connection not verified</div>
                            <div v-if="!advancedMode && !aldisDevice(device)" class="text--secondary">Open Advanced for device options.</div>
                            <div v-if="aldisDevice(device) && (advancedMode || aldisDevice(device)?.state !== 'current')" class="text--secondary">
                                Aldis: {{ aldisDevice(device)?.message || aldisDevice(device)?.state }}
                            </div>
                            <div v-if="busyAction === `${device.id}:legacy_update`" class="text--secondary mt-1">
                                {{ legacyUpdatePhase || 'Checking device' }}
                                <v-progress-linear indeterminate color="primary" height="3" />
                            </div>
                            <div v-if="advancedMode" class="text--disabled mcu-update-manager-device-id">
                                {{
                                    device.canbus_uuid ||
                                    device.serial ||
                                    device.display_id ||
                                    $t('Machine.McuUpdateManagerPanel.NoDeviceId')
                                }}
                            </div>
                            <v-expand-transition>
                                <div v-show="advancedMode && isDeviceExpanded(device)" class="mt-2">
                                    <v-alert
                                        v-if="device.last_operation && device.last_operation.status === 'failed'"
                                        dense
                                        text
                                        type="error"
                                        border="left"
                                        class="mt-2 mb-0">
                                        <div class="font-weight-medium">
                                            {{
                                                $t('Machine.McuUpdateManagerPanel.LastOperationFailed', {
                                                    action: device.last_operation.action || 'flash',
                                                })
                                            }}
                                        </div>
                                        <div v-if="device.last_operation.error" class="mt-1">
                                            {{ device.last_operation.error }}
                                        </div>
                                        <div
                                            v-if="device.last_operation.log"
                                            class="mt-1 text--secondary mcu-update-manager-device-id">
                                            {{ $t('Machine.McuUpdateManagerPanel.LogFile') }}:
                                            {{ device.last_operation.log }}
                                        </div>
                                    </v-alert>
                                    <v-alert
                                        v-if="device.recovery?.active"
                                        dense
                                        text
                                        type="warning"
                                        border="left"
                                        class="mt-2 mb-0">
                                        <div class="font-weight-medium">
                                            {{ $t('Machine.McuUpdateManagerPanel.RecoveryTitle') }}
                                        </div>
                                        <div class="mt-1">{{ recoveryText(device) }}</div>
                                        <v-btn small text color="primary" class="mt-1 px-0 mr-3" @click="refresh(true)">
                                            <v-icon small left>{{ mdiRadar }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.ScanAgain') }}
                                        </v-btn>
                                        <v-btn
                                            v-if="device.recovery.can_retry"
                                            small
                                            text
                                            color="warning"
                                            class="mt-1 px-0"
                                            :disabled="busy || printerIsPrinting"
                                            @click="retryRecovery(device)">
                                            <v-icon small left>{{ mdiHistory }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.RetrySafely') }}
                                        </v-btn>
                                    </v-alert>
                                    <v-alert
                                        v-if="device.actions?.needs_confirmation"
                                        dense
                                        text
                                        type="warning"
                                        border="left"
                                        class="mt-2 mb-0">
                                        {{
                                            isDfuDevice(device)
                                                ? $t('Machine.McuUpdateManagerPanel.DfuSelectHardware')
                                                : recommendationText(device)
                                        }}
                                    </v-alert>
                                    <v-alert
                                        v-if="device.actions?.requires_exact_profile"
                                        dense
                                        text
                                        type="warning"
                                        border="left"
                                        class="mt-2 mb-0">
                                        {{ $t('Machine.McuUpdateManagerPanel.ExactProfileRequired') }}
                                    </v-alert>
                                    <v-alert
                                        v-if="!isCartographer(device) && !isDfuDevice(device) && device.firmware_state"
                                        dense
                                        text
                                        :type="firmwareStateAlertType(device)"
                                        border="left"
                                        class="mt-2 mb-0">
                                        {{ firmwareStateText(device) }}
                                    </v-alert>
                                    <v-autocomplete
                                        v-if="canSelectHardwareProfile(device)"
                                        :value="selectedHardwareProfile(device)"
                                        dense
                                        outlined
                                        hide-details
                                        class="mt-2 mcu-update-manager-version-select"
                                        :items="hardwareProfileOptions(device)"
                                        item-text="label"
                                        item-value="value"
                                        :label="$t('Machine.McuUpdateManagerPanel.HardwareProfile')"
                                        :disabled="busy || !hardwareProfileOptions(device).length"
                                        @change="setSelectedHardwareProfile(device, $event)" />
                                    <template v-if="!isCartographer(device) && selectedCatalogProfile(device)">
                                        <v-alert v-if="selectedCatalogProfile(device)?.verification?.ready === false"
                                            dense text type="warning" border="left" class="mt-2 mb-0">
                                            <div class="font-weight-medium">Complete or review this profile's build settings before automatic firmware builds.</div>
                                            <div v-for="reason in selectedCatalogProfile(device)?.verification?.reasons ?? []"
                                                :key="reason" class="mt-1">{{ reason }}</div>
                                        </v-alert>
                                        <div class="mcu-update-manager-profile-settings mt-3">
                                            <div class="subtitle-2 mb-1">Profile settings</div>
                                            <div class="font-weight-medium mb-1">Klipper / Kalico</div>
                                            <div v-for="row in profileSettingsRows(selectedCatalogProfile(device)?.settings?.klipper)"
                                                :key="`klipper-${row.label}`" class="mcu-update-manager-profile-setting">
                                                <span class="text--secondary">{{ row.label }}</span><span>{{ row.value }}</span>
                                            </div>
                                            <div class="font-weight-medium mt-2 mb-1">Katapult</div>
                                            <div v-for="row in profileSettingsRows(selectedCatalogProfile(device)?.settings?.katapult)"
                                                :key="`katapult-${row.label}`" class="mcu-update-manager-profile-setting">
                                                <span class="text--secondary">{{ row.label }}</span><span>{{ row.value }}</span>
                                            </div>
                                            <div class="font-weight-medium mt-2 mb-1">Flashing</div>
                                            <div class="mcu-update-manager-profile-setting"><span class="text--secondary">Initial flash</span><span>{{ selectedCatalogProfile(device)?.settings?.initial_flash_method || 'Not specified' }}</span></div>
                                            <div class="mcu-update-manager-profile-setting"><span class="text--secondary">Update</span><span>{{ selectedCatalogProfile(device)?.settings?.update_method || 'Not specified' }}</span></div>
                                            <div v-if="selectedCatalogProfile(device)?.settings?.sources?.length" class="text--secondary mt-2">
                                                Source: {{ selectedCatalogProfile(device)?.settings?.sources?.[0] }}
                                            </div>
                                        </div>
                                    </template>
                                    <div v-if="canSelectHardwareProfile(device)" class="mt-2">
                                        <v-btn small text color="primary" :disabled="busy || !selectedHardwareProfile(device)"
                                            @click="openCustomProfile(selectedHardwareProfile(device), false, device.id)">
                                            <v-icon small left>{{ mdiContentCopy }}</v-icon>
                                            Customize profile
                                        </v-btn>
                                        <v-btn v-if="selectedProfileIsCustom(device)" small text color="primary" :disabled="busy"
                                            @click="openCustomProfile(selectedHardwareProfile(device), true, device.id)">
                                            <v-icon small left>{{ mdiPencil }}</v-icon>
                                            Edit custom profile
                                        </v-btn>
                                    </div>
                                    <div
                                        v-if="profileConfidence(device) && device.actions?.needs_confirmation"
                                        class="mt-2 d-flex align-center flex-wrap">
                                        <v-chip
                                            small
                                            label
                                            outlined
                                            :color="profileConfidence(device)?.color"
                                            class="mr-2 mb-1">
                                            {{ profileConfidence(device)?.label }}
                                        </v-chip>
                                        <v-chip
                                            v-for="reason in recommendedProfile(device)?.reasons ?? []"
                                            :key="reason"
                                            x-small
                                            label
                                            outlined
                                            class="mr-1 mb-1">
                                            {{ profileReasonLabel(reason) }}
                                        </v-chip>
                                    </div>
                                    <template v-if="isDfuDevice(device) && !isCartographer(device)">
                                        <div class="mt-3 mcu-update-manager-workflow">
                                            <div
                                                v-for="step in dfuGuideSteps(device)"
                                                :key="step.key"
                                                class="d-flex align-center mcu-update-manager-workflow-step"
                                                :class="`is-${step.state}`">
                                                <v-icon small class="mr-2" :color="workflowStepColor(step.state)">
                                                    {{ workflowStepIcon(step.state) }}
                                                </v-icon>
                                                <span>{{ step.label }}</span>
                                            </div>
                                        </div>
                                        <v-alert
                                            v-if="selectedHardwareProfile(device) !== device.confirmed_profile"
                                            dense
                                            text
                                            type="info"
                                            border="left"
                                            class="mt-2 mb-0">
                                            {{ $t('Machine.McuUpdateManagerPanel.DfuConfirmHardware') }}
                                        </v-alert>
                                        <v-select
                                            :value="selectedDfuTargetKey(device)"
                                            dense
                                            outlined
                                            hide-details
                                            class="mt-2 mcu-update-manager-version-select"
                                            :items="dfuTargetOptions(device)"
                                            item-text="label"
                                            item-value="value"
                                            :label="$t('Machine.McuUpdateManagerPanel.DfuFirmwareTarget')"
                                            :disabled="busy || !dfuTargetOptions(device).length"
                                            @change="setDfuTarget(device, $event)" />
                                        <v-btn
                                            color="warning"
                                            class="mt-2"
                                            :loading="busyAction === `${device.id}:dfu_flash`"
                                            :disabled="busy || !canFlashDfu(device) || printerIsPrinting"
                                            @click="flashDfu(device)">
                                            <v-icon left>{{ mdiFlash }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.DfuBuildAndFlash') }}
                                        </v-btn>
                                    </template>
                                    <v-alert
                                        v-if="isCartographer(device) && !device.config_source"
                                        dense
                                        text
                                        type="warning"
                                        border="left"
                                        class="mt-2 mb-0">
                                        {{ $t('Machine.McuUpdateManagerPanel.NotInPrinterCfg') }}
                                    </v-alert>
                                    <v-alert
                                        v-if="isCartographerPendingCan(device)"
                                        dense
                                        text
                                        :type="device.canbus_uuid ? 'info' : 'warning'"
                                        border="left"
                                        class="mt-2 mb-0">
                                        {{
                                            device.canbus_uuid
                                                ? $t('Machine.McuUpdateManagerPanel.CartographerCanUuidDetected')
                                                : $t('Machine.McuUpdateManagerPanel.CartographerAwaitingCanReconnect')
                                        }}
                                    </v-alert>
                                    <v-select
                                        v-if="isCartographer(device) && !isCartographerDfu(device)"
                                        :value="selectedCartographerFirmwareKeys[device.id]"
                                        dense
                                        outlined
                                        hide-details
                                        class="mt-2 mcu-update-manager-version-select"
                                        :items="cartographerVersionOptions(device)"
                                        item-text="label"
                                        item-value="value"
                                        :label="$t('Machine.McuUpdateManagerPanel.CartographerFirmware')"
                                        :disabled="busy || !cartographerVersionOptions(device).length"
                                        @change="setCartographerFirmwareKey(device, $event)" />
                                    <v-alert
                                        v-if="isCartographer(device) && device.vendor_firmware?.status !== 'ok'"
                                        dense
                                        text
                                        type="warning"
                                        border="left"
                                        class="mt-2 mb-0">
                                        {{
                                            device.vendor_firmware?.message ||
                                            $t('Machine.McuUpdateManagerPanel.VendorFirmwareMissing')
                                        }}
                                    </v-alert>
                                    <div v-if="isCartographer(device)" class="mt-2 mcu-update-manager-workflow">
                                        <v-progress-linear
                                            v-if="isCartographerFlashing(device)"
                                            indeterminate
                                            color="warning"
                                            height="3"
                                            class="mb-2" />
                                        <div
                                            v-for="step in activeCartographerWorkflowSteps(device)"
                                            :key="step.key"
                                            class="d-flex align-center mcu-update-manager-workflow-step"
                                            :class="`is-${step.state}`">
                                            <v-icon small class="mr-2" :color="workflowStepColor(step.state)">
                                                {{ workflowStepIcon(step.state) }}
                                            </v-icon>
                                            <span>{{ step.label }}</span>
                                        </div>
                                        <v-btn
                                            v-if="isCartographerUsb(device)"
                                            small
                                            depressed
                                            color="primary"
                                            class="mt-2 mr-2"
                                            :loading="busyAction === `${device.id}:cartographer_flash`"
                                            :disabled="
                                                busy ||
                                                !device.actions?.cartographer_usb_update_ready ||
                                                !selectedCartographerVersion(device) ||
                                                printerIsPrinting
                                            "
                                            @click="updateCartographerUsbFirmware(device)">
                                            <v-icon small left>{{ mdiFlash }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.CartographerUsbUpdateShort') }}
                                        </v-btn>
                                        <v-btn
                                            v-if="isCartographerCan(device)"
                                            small
                                            depressed
                                            color="primary"
                                            class="mt-2 mr-2"
                                            :loading="busyAction === `${device.id}:cartographer_flash`"
                                            :disabled="
                                                busy ||
                                                !device.actions?.vendor_flash_ready ||
                                                !selectedCartographerVersion(device) ||
                                                printerIsPrinting
                                            "
                                            @click="flashDevice(device)">
                                            <v-icon small left>{{ mdiFlash }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.CartographerCanUpdateShort') }}
                                        </v-btn>
                                        <v-btn
                                            v-if="isCartographerCan(device)"
                                            small
                                            depressed
                                            outlined
                                            color="warning"
                                            class="mt-2 mr-2"
                                            :loading="busyAction === `${device.id}:cartographer_flash`"
                                            :disabled="
                                                busy ||
                                                !device.actions?.cartographer_can_to_usb_ready ||
                                                !cartographerCanToUsbVersion(device) ||
                                                printerIsPrinting
                                            "
                                            @click="flashCartographerCanToUsb(device)">
                                            <v-icon small left>{{ mdiUsb }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.CartographerCanToUsbShort') }}
                                        </v-btn>
                                        <v-btn
                                            v-if="isCartographerPendingCan(device)"
                                            small
                                            depressed
                                            color="warning"
                                            class="mt-2 mr-2"
                                            :loading="busyAction === `${device.id}:cartographer_usb_to_can`"
                                            :disabled="
                                                busy ||
                                                !device.actions?.cartographer_usb_to_can_flash_ready ||
                                                !selectedCartographerVersion(device) ||
                                                printerIsPrinting
                                            "
                                            @click="flashCartographerUsbToCanFirmware(device)">
                                            <v-icon small left>{{ mdiFlash }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.CartographerFlashCanAfterReconnect') }}
                                        </v-btn>
                                        <v-btn
                                            v-if="isCartographerUsb(device)"
                                            small
                                            depressed
                                            color="warning"
                                            class="mt-2"
                                            :loading="busyAction === `${device.id}:cartographer_usb_to_can`"
                                            :disabled="
                                                busy ||
                                                !device.actions?.cartographer_usb_to_can_ready ||
                                                printerIsPrinting
                                            "
                                            @click="switchCartographerUsbToCan(device)">
                                            <v-icon small left>{{ mdiSwapHorizontal }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.CartographerUsbToCanShort') }}
                                        </v-btn>
                                        <v-btn
                                            v-if="isCartographerDfu(device)"
                                            small
                                            depressed
                                            outlined
                                            color="warning"
                                            class="mt-2 ml-0 ml-sm-2 mr-2"
                                            :loading="busyAction === `${device.id}:cartographer_dfu_flash`"
                                            :disabled="
                                                busy ||
                                                !device.actions?.cartographer_dfu_usb_ready ||
                                                !cartographerDfuVersion(device, 'USB') ||
                                                printerIsPrinting
                                            "
                                            @click="flashCartographerDfu(device, 'USB')">
                                            <v-icon small left>{{ mdiUsb }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.CartographerDfuUsbShort') }}
                                        </v-btn>
                                        <v-btn
                                            v-if="isCartographerDfu(device)"
                                            small
                                            depressed
                                            outlined
                                            color="warning"
                                            class="mt-2"
                                            :loading="busyAction === `${device.id}:cartographer_dfu_flash`"
                                            :disabled="
                                                busy ||
                                                !device.actions?.cartographer_dfu_can_ready ||
                                                !cartographerDfuVersion(device, 'CAN') ||
                                                printerIsPrinting
                                            "
                                            @click="flashCartographerDfu(device, 'CAN')">
                                            <v-icon small left>{{ mdiSwapHorizontal }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.CartographerDfuCanShort') }}
                                        </v-btn>
                                    </div>
                                    <div
                                        v-if="!isCartographer(device) && activeStandardWorkflowSteps(device).length"
                                        class="mt-2 mcu-update-manager-workflow">
                                        <v-progress-linear indeterminate color="warning" height="3" class="mb-2" />
                                        <div
                                            v-for="step in activeStandardWorkflowSteps(device)"
                                            :key="step.key"
                                            class="d-flex align-center mcu-update-manager-workflow-step"
                                            :class="`is-${step.state}`">
                                            <v-icon small class="mr-2" :color="workflowStepColor(step.state)">
                                                {{ workflowStepIcon(step.state) }}
                                            </v-icon>
                                            <span>{{ step.label }}</span>
                                        </div>
                                    </div>
                                    <div
                                        v-if="device.artifact_history?.length"
                                        class="mt-3 d-flex align-center flex-wrap">
                                        <v-select
                                            :value="selectedArtifactRef(device)"
                                            dense
                                            outlined
                                            hide-details
                                            class="mcu-update-manager-version-select mr-2 mb-2"
                                            :items="artifactHistoryOptions(device)"
                                            :label="$t('Machine.McuUpdateManagerPanel.FirmwareHistory')"
                                            @change="setSelectedArtifactRef(device, $event)" />
                                        <v-btn
                                            small
                                            outlined
                                            color="warning"
                                            class="mb-2"
                                            :disabled="busy || !selectedArtifactRef(device) || printerIsPrinting"
                                            @click="flashSelectedArtifact(device)">
                                            <v-icon small left>{{ mdiHistory }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.RestoreSelected') }}
                                        </v-btn>
                                    </div>
                                    <div v-if="device.printer_cfg_snippet" class="mt-3">
                                        <div class="d-flex align-center">
                                            <span class="text--secondary">
                                                {{ $t('Machine.McuUpdateManagerPanel.PrinterCfgEntry') }}
                                            </span>
                                            <v-btn icon small color="primary" @click="copyPrinterCfg(device)">
                                                <v-icon small>{{ mdiContentCopy }}</v-icon>
                                            </v-btn>
                                        </div>
                                        <pre class="mb-0 mcu-update-manager-config-snippet">{{
                                            device.printer_cfg_snippet
                                        }}</pre>
                                    </div>
                                    <div v-if="device.last_operation?.log" class="mt-2">
                                        <v-btn small text color="primary" class="px-0" @click="toggleDeviceLog(device)">
                                            <v-icon small left>{{ mdiFileDocumentOutline }}</v-icon>
                                            {{
                                                isDeviceLogExpanded(device)
                                                    ? $t('Machine.McuUpdateManagerPanel.HideLog')
                                                    : $t('Machine.McuUpdateManagerPanel.ShowLog')
                                            }}
                                        </v-btn>
                                        <v-btn small text color="primary" @click="downloadDeviceLog(device)">
                                            <v-icon small left>{{ mdiDownload }}</v-icon>
                                            {{ $t('Machine.McuUpdateManagerPanel.DownloadLog') }}
                                        </v-btn>
                                        <pre
                                            v-if="shouldShowDeviceLog(device) && device.last_operation?.log_tail"
                                            class="mt-2 mb-0 mcu-update-manager-log-tail"
                                            >{{ device.last_operation.log_tail }}</pre
                                        >
                                    </div>
                                </div>
                            </v-expand-transition>
                        </v-col>
                        <v-col class="col-auto pr-6 text-right" align-self="center">
                            <v-chip v-if="aldisCanUpdate(device) || canUpdateLegacy(device)" small label outlined color="primary"
                                class="minwidth-0 px-2 text-uppercase" :disabled="busy || aldisRunning || printerIsPrinting"
                                @click="aldisCanUpdate(device) ? updateWithAldis(device) : updateLegacy(device)">
                                <v-icon small class="mr-1">{{ mdiProgressUpload }}</v-icon>{{ $t('Machine.UpdatePanel.Update') }}
                            </v-chip>
                            <v-chip v-else-if="aldisCanDowngrade(device)" small label outlined color="warning"
                                class="minwidth-0 px-2 text-uppercase" :disabled="busy || aldisRunning || printerIsPrinting"
                                @click="downgradeWithAldis(device)">
                                <v-icon small class="mr-1">{{ mdiProgressUpload }}</v-icon>Downgrade
                            </v-chip>
                            <v-chip v-else-if="aldisFirmwareNewer(device)" small label outlined color="warning"
                                class="minwidth-0 px-2">Firmware newer than host</v-chip>
                            <v-chip v-else-if="aldisDevice(device)?.state === 'current'" small label outlined color="success"
                                class="minwidth-0 px-2 text-uppercase"><v-icon small class="mr-1">{{ mdiCheck }}</v-icon>{{ $t('Machine.UpdatePanel.UpToDate') }}</v-chip>
                            <v-tooltip v-if="advancedMode" top>
                                <template #activator="{ on, attrs }">
                                    <v-btn
                                        icon
                                        color="primary"
                                        v-bind="attrs"
                                        @click="toggleDeviceExpanded(device)"
                                        v-on="on">
                                        <v-icon>{{ isDeviceExpanded(device) ? mdiChevronUp : mdiChevronDown }}</v-icon>
                                    </v-btn>
                                </template>
                                <span>{{ $t('Machine.McuUpdateManagerPanel.Details') }}</span>
                            </v-tooltip>
                            <div v-if="advancedMode && isDeviceExpanded(device)" class="mcu-update-manager-action-buttons">
                                <v-tooltip v-if="device.actions?.needs_confirmation" top>
                                    <template #activator="{ on, attrs }">
                                        <v-btn
                                            icon
                                            color="primary"
                                            :loading="busyAction === `${device.id}:confirm`"
                                            :disabled="busy || !selectedHardwareProfile(device)"
                                            v-bind="attrs"
                                            @click="confirmDevice(device)"
                                            v-on="on">
                                            <v-icon>{{ mdiCheckCircle }}</v-icon>
                                        </v-btn>
                                    </template>
                                    <span>{{ $t('Machine.McuUpdateManagerPanel.ConfirmProfile') }}</span>
                                </v-tooltip>
                                <v-tooltip v-else-if="canSelectHardwareProfile(device)" top>
                                    <template #activator="{ on, attrs }">
                                        <v-btn
                                            icon
                                            color="primary"
                                            :loading="busyAction === `${device.id}:confirm`"
                                            :disabled="
                                                busy ||
                                                !selectedHardwareProfile(device) ||
                                                selectedHardwareProfile(device) === device.confirmed_profile
                                            "
                                            v-bind="attrs"
                                            @click="confirmDevice(device)"
                                            v-on="on">
                                            <v-icon>{{ mdiCheckCircle }}</v-icon>
                                        </v-btn>
                                    </template>
                                    <span>{{ $t('Machine.McuUpdateManagerPanel.SaveProfile') }}</span>
                                </v-tooltip>
                                <v-tooltip v-if="!device.actions?.vendor_managed && !isDfuDevice(device)" top>
                                    <template #activator="{ on, attrs }">
                                        <v-btn
                                            icon
                                            color="primary"
                                            :loading="busyAction === `${device.id}:build`"
                                            :disabled="busy || !device.actions?.can_build"
                                            v-bind="attrs"
                                            @click="runDeviceAction('build', device)"
                                            v-on="on">
                                            <v-icon>{{ mdiHammerWrench }}</v-icon>
                                        </v-btn>
                                    </template>
                                    <span>{{ $t('Machine.McuUpdateManagerPanel.Build') }}</span>
                                </v-tooltip>
                                <v-tooltip v-if="!isCartographer(device) && !isDfuDevice(device)" top>
                                    <template #activator="{ on, attrs }">
                                        <v-btn
                                            icon
                                            color="warning"
                                            :loading="busyAction === `${device.id}:flash`"
                                            :disabled="busy || !canFlashDevice(device) || printerIsPrinting"
                                            v-bind="attrs"
                                            @click="flashDevice(device)"
                                            v-on="on">
                                            <v-icon>{{ mdiFlash }}</v-icon>
                                        </v-btn>
                                    </template>
                                    <span>{{ $t('Machine.McuUpdateManagerPanel.Flash') }}</span>
                                </v-tooltip>
                                <v-tooltip v-if="!isDfuDevice(device)" top>
                                    <template #activator="{ on, attrs }">
                                        <v-btn
                                            icon
                                            color="green"
                                            :loading="busyAction === `${device.id}:verify`"
                                            :disabled="busy || !device.actions?.can_verify"
                                            v-bind="attrs"
                                            @click="runDeviceAction('verify', device)"
                                            v-on="on">
                                            <v-icon>{{ mdiShieldCheck }}</v-icon>
                                        </v-btn>
                                    </template>
                                    <span>{{ $t('Machine.McuUpdateManagerPanel.Verify') }}</span>
                                </v-tooltip>
                            </div>
                        </v-col>
                    </v-row>
                </template>
            </template>

            <v-row v-else class="mt-0 mb-0">
                <v-col class="px-6">
                    <p v-if="loaded" class="text-center text--disabled mb-0">
                        {{ $t('Machine.McuUpdateManagerPanel.NoDevices') }}
                    </p>
                </v-col>
            </v-row>
            <div v-if="status && devices.length && !nativeFirmwareUpdates" class="px-6 py-3 text-center">
                <v-btn color="primary" text small :disabled="busy || aldisRunning || printerIsPrinting || !aldisUpdateCandidates.length"
                    @click="openUpdateAllDialog"><v-icon left>{{ mdiProgressUpload }}</v-icon>Update all MCU</v-btn>
                <div v-if="!aldisUpdateCandidates.length" class="text--secondary caption mt-1">
                    No MCU devices are currently eligible for Aldis bulk update. Legacy firmware and vendor-managed devices require individual updates.
                </div>
                <div v-else-if="aldisUpdateCandidates.length < devices.length" class="text--secondary caption mt-1">
                    Only devices eligible for Aldis updates are included; other devices require individual updates.
                </div>
            </div>
        </v-card-text>
        <v-dialog v-model="deviceWizard" max-width="760" scrollable>
            <panel title="Add device" :icon="mdiChip" :margin-bottom="false">
                <v-card-text class="pt-4">
                    <template v-if="wizardKatapultFlashed">
                        <v-alert dense text type="success">Katapult was written. Klipper / Kalico has not been installed yet.</v-alert>
                        <div class="text--secondary mb-3">You can cancel setup here. No further firmware will be flashed unless you start the next step.</div>
                        <div class="subtitle-2">Reconnect for the selected board</div>
                        <ol class="mt-2">
                            <li v-for="(step, index) in wizardReconnectSteps" :key="index">{{ step }}</li>
                        </ol>
                        <div v-if="wizardSourceUrl" class="mt-2"><a :href="wizardSourceUrl" target="_blank" rel="noopener noreferrer">Board documentation and images</a></div>
                        <v-btn small outlined color="primary" class="mt-4" :loading="loading" :disabled="busy || printerIsPrinting" @click="scanForWizard"><v-icon small left>{{ mdiRadar }}</v-icon>Scan for devices</v-btn>
                        <v-alert v-if="wizardTarget === 'katapult:usb'" dense text type="info" class="mt-3">Reconnect and scan, then select this board's USB Katapult serial.</v-alert>
                        <v-alert v-else-if="wizardScanned && wizardKatapultNodes.length" dense text type="info" class="mt-3">CAN Katapult detected: {{ wizardKatapultNodes.join(', ') }}. Verify the UUID belongs to this board. Installing Klipper / Kalico from this wizard is not yet supported.</v-alert>
                        <div v-else-if="wizardScanned" class="text--secondary mt-3">No CAN Katapult detected. Check the board connection, power, CAN interface and bitrate, then scan again.</div>
                    </template>
                    <template v-else>
                    <v-alert dense text type="warning">Choose the exact hardware revision and verify the settings before flashing. A DFU USB ID does not identify the board.</v-alert>
                    <v-select v-model="wizardVendor" :items="wizardVendors" label="Manufacturer" outlined dense @change="wizardProfileId = ''; wizardTarget = ''" />
                    <v-autocomplete v-model="wizardProfileId" :items="wizardProfileOptions" item-text="label" item-value="value" label="Board and revision" outlined dense @change="wizardTarget = ''" />
                    <template v-if="wizardProfile">
                        <v-btn v-if="wizardProfile.custom_template" small text color="primary" @click="openCustomProfile(wizardProfileId)"><v-icon small left>{{ mdiContentCopy }}</v-icon>Customize profile</v-btn>
                        <v-alert v-if="wizardProfile.verification?.ready === false" dense text type="warning">This profile needs complete build settings. Review the details before continuing.</v-alert>
                        <v-alert v-if="!wizardProfile.supports_dfu" dense text type="warning">The instructions are available, but automatic flashing is not supported for this profile.</v-alert>
                        <div v-if="wizardProcessor" class="text--secondary mb-4">Processor: {{ wizardProcessor }}. Verify the marking on the board; DFU does not identify the processor.</div>
                        <div class="subtitle-2 mt-3">{{ wizardProfile.initial_flash?.boot_vid_pid ? 'Enter BOOTSEL mode' : 'Enter DFU mode' }}</div>
                        <ol v-if="wizardProfile.initial_flash?.physical_steps?.length" class="mt-2">
                            <li v-for="(step, index) in wizardProfile.initial_flash.physical_steps" :key="index">{{ step }}</li>
                        </ol>
                        <div v-else class="text--secondary">No board-specific instructions are available. Consult the manufacturer's documentation before continuing.</div>
                        <div v-if="wizardSourceUrl" class="mt-2"><a :href="wizardSourceUrl" target="_blank" rel="noopener noreferrer">Board documentation and images</a></div>
                        <v-btn small outlined color="primary" class="mt-4" :loading="loading" :disabled="busy || printerIsPrinting" @click="scanForWizard"><v-icon small left>{{ mdiRadar }}</v-icon>Scan for devices</v-btn>
                        <div v-if="wizardScanned" class="text--secondary mt-2">DFU devices: {{ detectedDfuCount }} · BOOTSEL devices: {{ detectedBootselCount }} · CAN Katapult devices: {{ wizardKatapultNodes.length }}</div>
                        <v-select v-model="wizardDeviceId" :items="wizardDfuDevices" item-text="label" item-value="value" :label="wizardProfile.initial_flash?.boot_vid_pid ? 'BOOTSEL device' : 'DFU device'" outlined dense class="mt-4" :disabled="!wizardDfuDevices.length" />
                        <div v-if="wizardScanned && !wizardDfuDevices.length" class="text--secondary">No matching bootloader device found. Check the board connection and bootloader entry, then scan again.</div>
                        <v-alert v-if="wizardKatapultNodes.length" dense text type="info" class="mt-3">Katapult detected: {{ wizardKatapultNodes.join(', ') }}. Setting up an existing CAN Katapult is not yet supported by this wizard.</v-alert>
                        <v-select v-model="wizardTarget" :items="wizardTargets" item-text="label" item-value="value" label="Firmware to flash" outlined dense class="mt-4" :disabled="!wizardTargets.length" />
                        <div v-if="wizardTarget.startsWith('katapult:')" class="text--secondary mb-3">This step installs Katapult only. Klipper/Kalico must be installed separately after the device reconnects.</div>
                        <details v-if="wizardReconnectSteps.length" class="mb-3">
                            <summary>After flashing Katapult</summary>
                            <ol><li v-for="(step, index) in wizardReconnectSteps" :key="index">{{ step }}</li></ol>
                        </details>
                        <div class="subtitle-2">{{ wizardTarget.startsWith('katapult:') ? 'Klipper / Kalico settings (for the next step)' : 'Klipper / Kalico settings' }}</div>
                        <v-alert v-if="wizardKlipperSettings?.communication === 'usb_to_canbus_bridge'" dense text type="info" class="mt-2">USB-CAN bridge: verify the CAN RX/TX pin pair below. To change it, customize the profile before flashing.</v-alert>
                        <div v-for="row in profileSettingsRows(wizardKlipperSettings)" :key="`wizard-klipper-${row.label}`" class="mcu-update-manager-profile-setting"><span class="text--secondary">{{ row.label }}</span><span>{{ row.value }}</span></div>
                        <div v-if="wizardTarget.startsWith('katapult:')" class="subtitle-2 mt-3">Katapult settings (flashed in this step)</div>
                        <div v-for="row in wizardTarget.startsWith('katapult:') ? profileSettingsRows(wizardKatapultSettings) : []" :key="`wizard-katapult-${row.label}`" class="mcu-update-manager-profile-setting"><span class="text--secondary">{{ row.label }}</span><span>{{ row.value }}</span></div>
                        <v-checkbox v-model="wizardConfirmed" label="I verified the board revision, processor, connection and firmware settings" hide-details />
                    </template>
                    </template>
                    <template v-if="wizardScanned && wizardProfile?.verification?.ready && wizardProfile.settings?.katapult?.communication === 'usb' && wizardProfile.settings?.klipper?.architecture === 'stm32' && wizardUsbCandidates.length">
                        <v-select v-model="wizardUsbSerial" :items="wizardUsbCandidates" label="Install application via existing USB Katapult" outlined dense class="mt-4" />
                        <v-btn outlined color="primary" :disabled="busy || loading || printerIsPrinting || !wizardUsbCandidates.includes(wizardUsbSerial)" @click="flashUsbApplication">Flash Klipper / Kalico</v-btn>
                    </template>
                </v-card-text>
                <v-divider />
                <v-card-actions><v-spacer /><v-btn text @click="cancelDeviceWizard">Cancel setup</v-btn><v-btn v-if="!wizardKatapultFlashed" color="warning" text :disabled="!wizardCanFlash" @click="flashFromWizard">Build and flash</v-btn></v-card-actions>
            </panel>
        </v-dialog>
        <v-dialog v-model="confirmationDialog" persistent scrollable max-width="600">
            <panel title="Are you sure?" :icon="mdiProgressQuestion" :margin-bottom="false">
                <v-card-text class="pt-4">
                    <v-alert dense text type="warning" style="white-space: pre-wrap">{{ confirmationMessage }}</v-alert>
                    <v-checkbox v-model="confirmationUnderstood" label="I understand the risks" hide-details />
                </v-card-text>
                <v-divider />
                <v-card-actions><v-spacer /><v-btn text @click="resolveConfirmation(false)">Abort</v-btn><v-btn text color="primary" :disabled="!confirmationUnderstood" @click="resolveConfirmation(true)">Continue</v-btn></v-card-actions>
            </panel>
        </v-dialog>
        <v-dialog v-model="operationDialog" persistent max-width="800" scrollable>
            <panel :title="operationDialogKind === 'host' ? 'Klipper / Kalico host' : (operationDialogRunning ? 'Updating firmware' : 'Firmware update finished')" :icon="mdiProgressUpload" :margin-bottom="false">
                <v-card-text>
                    <div class="mb-2">{{ operationDialogDevice }} · {{ operationDialogPhase }}</div>
                    <v-progress-linear v-if="operationDialogRunning" indeterminate color="primary" class="mb-3" />
                    <v-alert v-if="operationDialogError" dense text type="error">{{ operationDialogError }}</v-alert>
                    <v-alert v-if="operationDialogWarning" dense text type="warning">{{ operationDialogWarning }}</v-alert>
                    <pre ref="operationLog" class="mcu-update-manager-log-tail" style="white-space: pre-wrap; overflow: auto; max-height: 48vh" @scroll="onOperationLogScroll">{{ operationDialogText || 'Waiting for output...' }}</pre>
                </v-card-text>
                <v-divider />
                <v-card-actions><v-spacer /><v-btn v-if="operationRecoveryRequired" color="warning" text @click="acknowledgeRecovery">Acknowledge recovery</v-btn><v-btn v-if="wizardKatapultFlashed && operationDialogJobId === wizardKatapultJobId && !operationDialogRunning" color="primary" text @click="continueWizardAfterKatapult">Continue setup</v-btn><v-btn text @click="operationDialog = false">{{ operationDialogRunning ? 'Hide' : 'Close' }}</v-btn></v-card-actions>
            </panel>
        </v-dialog>
        <v-dialog v-model="singleUpdateDialog" persistent max-width="600" scrollable>
            <panel :title="$t('Machine.UpdatePanel.AreYouSure')" :icon="mdiProgressQuestion" :margin-bottom="false" card-class="machine-update-hint-dialog">
                <template #buttons><v-btn icon tile @click="singleUpdateDialog = false"><v-icon>{{ mdiCloseThick }}</v-icon></v-btn></template>
                <v-card-text>
                    <v-alert dense text border="left" type="warning" class="mt-2">
                        <template v-if="singleUpdateKind === 'downgrade'">This will downgrade firmware on <strong>{{ singleUpdateDeviceName }}</strong>. An incompatible configuration or bootloader can leave the device unavailable. Verify the target and prepare a recovery method.</template>
                        <template v-else>Firmware will be built and flashed for <strong>{{ singleUpdateDeviceName }}</strong>.</template>
                        Klipper will stop during the update.
                        <div class="mt-2">Target: {{ singleUpdateTarget }}</div>
                        <div v-if="singleUpdateKind === 'legacy' && singleUpdateSourceCommit" class="mt-2">Source commit: {{ singleUpdateSourceCommit }}</div>
                        <template v-if="singleUpdateProfileName">
                            <div class="mt-2">Profile: {{ singleUpdateProfileName }}</div>
                            <div v-for="row in singleUpdateSettings" :key="row.label">{{ row.label }}: {{ row.value }}</div>
                        </template>
                    </v-alert>
                    <v-checkbox v-model="singleUpdateConfirmed" :label="$t('Machine.UpdatePanel.IUnderstandTheRisks')" hide-details />
                </v-card-text>
                <v-divider />
                <v-card-actions><v-spacer /><v-btn text @click="singleUpdateDialog = false">{{ $t('Machine.UpdatePanel.Abort') }}</v-btn>
                    <v-btn text color="primary" :disabled="!singleUpdateConfirmed || busy || aldisRunning || printerIsPrinting" @click="confirmSingleUpdate">{{ singleUpdateKind === 'downgrade' ? 'Start downgrade' : $t('Machine.UpdatePanel.StartUpdate') }}</v-btn>
                </v-card-actions>
            </panel>
        </v-dialog>
        <v-dialog v-model="updateAllDialog" persistent max-width="600" scrollable>
            <panel title="Update all MCU?" :icon="mdiProgressQuestion" :margin-bottom="false" card-class="machine-update-hint-dialog">
                <template #buttons><v-btn icon tile @click="updateAllDialog = false"><v-icon>{{ mdiCloseThick }}</v-icon></v-btn></template>
                <v-card-text>
                    <v-alert dense text border="left" type="warning">
                        The following MCU devices will be updated to the running host version. Klipper will be stopped during the update.
                    </v-alert>
                    <div v-for="name in pendingUpdateNames" :key="name" class="py-1">{{ name }}</div>
                    <div v-if="pendingUpdateNames.length < devices.length" class="text--secondary mt-2">
                        Other devices, including unsupported and vendor-managed devices, are not included.
                    </div>
                    <v-checkbox v-model="updateAllConfirmed" :label="$t('Machine.UpdatePanel.IUnderstandTheRisks')" hide-details />
                </v-card-text>
                <v-divider />
                <v-card-actions><v-spacer /><v-btn text @click="updateAllDialog = false">{{ $t('Machine.UpdatePanel.Abort') }}</v-btn>
                    <v-btn text color="primary" :disabled="!updateAllConfirmed || busy || aldisRunning || printerIsPrinting" @click="updateAllWithAldis">{{ $t('Machine.UpdatePanel.StartUpdate') }}</v-btn>
                </v-card-actions>
            </panel>
        </v-dialog>
        <v-dialog v-model="customProfileDialog" max-width="760" scrollable>
            <v-card>
                <v-card-title>{{ editingCustomProfileId ? 'Edit custom profile' : 'New custom profile' }}</v-card-title>
                <v-card-text>
                    <v-alert v-if="customProfileError" dense text type="error">{{ customProfileError }}</v-alert>
                    <v-alert v-if="customHardwareOptionsError" dense text type="error">
                        Hardware choices could not be loaded: {{ customHardwareOptionsError }}
                        Update the mcu-update-manager backend and restart Moonraker.
                        <v-btn small text color="error" :loading="customHardwareOptionsLoading" @click="loadCustomHardwareOptions">Retry</v-btn>
                    </v-alert>
                    <v-alert dense text type="warning">
                        Verify the exact board revision, pins and bootloader offset before building or flashing.
                        Saving a profile does not flash a device.
                    </v-alert>
                    <v-autocomplete v-if="!editingCustomProfileId" v-model="customProfileTemplateId"
                        :items="customProfileTemplates" item-text="label" item-value="value"
                        label="Start from an existing profile (optional)" clearable outlined dense
                        :disabled="customProfileSaving || customHardwareOptionsLoading || !!customHardwareOptionsError" @change="loadCustomProfileTemplate" />
                    <v-row dense>
                        <v-col cols="12" sm="7"><v-text-field v-model="customProfileFields.name" label="Profile name" outlined dense /></v-col>
                        <v-col cols="12" sm="5"><v-text-field v-model="customProfileFields.vendor" label="Vendor" outlined dense /></v-col>
                        <v-col cols="12"><v-select v-model="customProfileFields.family" label="Category" outlined dense
                            :items="['mainboard', 'toolhead', 'expansion', 'mmu', 'cartographer', 'beacon']" /></v-col>
                        <v-col cols="12" class="subtitle-2">Klipper / Kalico</v-col>
                        <v-col cols="12" sm="6"><v-select v-model="customProfileFields.architecture" label="Micro-controller architecture" outlined dense
                            :items="['stm32', 'rp2040']" @change="customArchitectureChanged" /></v-col>
                        <v-col cols="12" sm="6"><v-select v-model="customProfileFields.processor" label="Processor model" outlined dense
                            :items="customProcessorOptions" @change="customProcessorChanged" /></v-col>
                        <v-col cols="12" sm="6"><v-select v-model="customProfileFields.bootloader_offset" label="Bootloader offset" outlined dense
                            :items="customBootloaderOffsets" @change="customOffsetChanged" /></v-col>
                        <v-col v-if="customProfileFields.architecture === 'stm32'" cols="12" sm="6"><v-select v-model="customProfileFields.clock_reference" label="Clock reference" outlined dense
                            :items="customProcessor?.clock_references ?? []" /></v-col>
                        <v-col cols="12" sm="6"><v-select v-model="customCommunicationChoice" label="Communication interface" outlined dense
                            :items="customCommunicationChoices" item-text="label" item-value="value" :disabled="!customProcessor" /></v-col>
                        <v-col v-if="customProfileFields.communication === 'usb_to_canbus_bridge'" cols="12" sm="6">
                            <v-select v-model="customCanPins" label="CAN bus interface" outlined dense
                                :items="customCanPinChoices" item-text="label" item-value="value" :disabled="!customProcessor" /></v-col>
                        <v-col v-if="customProfileFields.communication !== 'canbus' && customProfileFields.architecture === 'stm32'" cols="12" sm="6">
                            <v-select v-model="customProfileFields.usb_pins" label="USB pins" outlined dense :items="['PA11/PA12']" /></v-col>
                        <v-col cols="12" sm="6"><v-select v-model="customProfileFields.chip" label="Detected MCU chip" outlined dense
                            :items="customProcessor?.chips ?? []" :disabled="!customProcessor" /></v-col>
                        <v-col cols="12" sm="6"><v-select v-model="customProfileFields.transport" label="Detected transport" outlined dense
                            :items="[customProfileFields.communication === 'usb' ? 'usb' : 'can']" disabled /></v-col>
                        <v-col cols="12" sm="6"><v-select v-model="customProfileFields.flash_method" label="Update method" outlined dense
                            :items="customFlashMethods" /></v-col>
                        <v-col cols="12" sm="6"><v-select v-model="customProfileFields.initial_flash_method" label="Initial flash method" outlined dense
                            :items="customProfileFields.architecture === 'rp2040' ? ['rp2040_bootsel_make_flash'] : ['dfu_util', 'klipper_make_flash_dfu', 'sdcard']" /></v-col>
                        <v-col v-if="customProfileFields.architecture === 'stm32' && customProfileFields.initial_flash_method !== 'sdcard'" cols="12" sm="6">
                            <v-select v-model="customProfileFields.dfu_vid_pid" label="DFU VID:PID" outlined dense :items="['0483:df11']" /></v-col>
                        <v-col cols="12"><v-checkbox v-model="customProfileFields.use_katapult" label="Build Katapult for this board" hide-details @change="customKatapultChanged" /></v-col>
                        <template v-if="customProfileFields.use_katapult">
                            <v-col cols="12" class="subtitle-2">Katapult</v-col>
                            <v-col cols="12" sm="6"><v-select v-model="customProfileFields.application_start_offset"
                                label="Katapult application start offset" outlined dense disabled
                                :items="[customProfileFields.bootloader_offset]" /></v-col>
                            <v-col v-if="customProfileFields.architecture === 'stm32'" cols="12" sm="6"><v-select v-model="customProfileFields.bootloader_clock_reference"
                                label="Katapult clock reference" outlined dense
                                :items="customProcessor?.clock_references ?? []" /></v-col>
                            <v-col cols="12" sm="6"><v-select v-model="customKatapultCommunicationChoice"
                                label="Katapult communication interface" outlined dense
                                :items="customKatapultCommunicationChoices" item-text="label" item-value="value" :disabled="!customProcessor" /></v-col>
                            <v-col v-if="customProfileFields.bootloader_communication === 'usb' && customProfileFields.architecture === 'stm32'" cols="12" sm="6">
                                <v-select v-model="customProfileFields.bootloader_usb_pins" label="Katapult USB pins" outlined dense :items="['PA11/PA12']" /></v-col>
                        </template>
                    </v-row>
                </v-card-text>
                <v-card-actions>
                    <v-spacer />
                    <v-btn text @click="customProfileDialog = false">Cancel</v-btn>
                    <v-btn color="primary" :loading="customProfileSaving" :disabled="!customProcessor || !!customHardwareOptionsError" @click="saveCustomProfile">Save profile</v-btn>
                </v-card-actions>
            </v-card>
        </v-dialog>
    </panel>
</template>

<script lang="ts">
import { Component, Mixins, Prop, Watch } from 'vue-property-decorator'
import McuFrontendMixin from './McuFrontendMixin'
import Panel from './McuPanel.vue'
import { isRecord } from './mcu-helpers'
import {
    mdiCheck,
    mdiCloseThick,
    mdiProgressUpload,
    mdiProgressQuestion,
    mdiAlertCircleOutline,
    mdiCheckCircle,
    mdiCheckboxBlankCircleOutline,
    mdiChevronDown,
    mdiChevronUp,
    mdiChip,
    mdiContentCopy,
    mdiFileDocumentOutline,
    mdiDownload,
    mdiFlash,
    mdiHammerWrench,
    mdiHistory,
    mdiProgressClock,
    mdiPlus,
    mdiPencil,
    mdiRadar,
    mdiShieldCheck,
    mdiSourceBranch,
    mdiSwapHorizontal,
    mdiUsb,
} from '@mdi/js'

class McuUpdateManagerApiError extends Error {
    constructor(
        message: string,
        readonly status: number
    ) {
        super(message)
    }
}

interface FirmwareVersionOption {
    version?: string
    subject?: string
    available?: boolean
    flavour?: 'full' | 'lite'
    kind: string
    label: string
    ref?: string | null
    value: string
}

interface McuUpdateManagerArtifact {
    exists?: boolean
    path?: string
    profile?: {
        id?: string
        name?: string
    }
    sha256?: string
    size?: number
    status?: string
}

interface McuUpdateManagerProfileMatch {
    id: string
    name?: string
    reasons?: string[]
    score?: number
}

interface McuUpdateManagerArtifactHistory {
    created_at?: string
    exists?: boolean
    kind?: string
    label?: string
    path?: string
    ref?: string
}

interface McuUpdateManagerOperation {
    action?: string
    completed_at?: string
    current_step?: string
    detected_serial?: string
    error?: string
    warning?: string
    log?: string
    log_tail?: string
    metadata?: string
    started_at?: string
    status?: string
    printer_cfg_snippet?: string
    steps?: Array<{
        id?: string
        label?: string
        status?: string
    }>
}

interface McuUpdateManagerDevice {
    actions?: {
        can_build?: boolean
        can_flash?: boolean
        can_verify?: boolean
        needs_confirmation?: boolean
        vendor_flash_ready?: boolean
        vendor_managed?: boolean
        cartographer_can_to_usb_ready?: boolean
        cartographer_usb_to_can_ready?: boolean
        cartographer_usb_update_ready?: boolean
        cartographer_dfu_usb_ready?: boolean
        cartographer_dfu_can_ready?: boolean
        cartographer_usb_to_can_flash_ready?: boolean
        requires_exact_profile?: boolean
    }
    artifact?: McuUpdateManagerArtifact | null
    artifact_history?: McuUpdateManagerArtifactHistory[]
    canbus_uuid?: string
    can_interface?: string
    confirmation_status?: string
    confirmed_profile?: string
    confirmed_by_user?: boolean
    config_source?: {
        file?: string
        line?: number
    } | null
    detected_chip?: string
    display_id?: string
    firmware_state?: {
        already_matching?: boolean
        artifact_ready?: boolean
        artifact_version?: string
        needs_build?: boolean
        needs_flash?: boolean
        runtime_version?: string
        status?: string
    }
    firmware_version?: string
    runtime_app?: string | null
    id: string
    last_operation?: McuUpdateManagerOperation | null
    likely_profiles?: McuUpdateManagerProfileMatch[]
    mcu_section?: string
    name?: string
    serial?: string
    printer_cfg_snippet?: string | null
    recovery?: {
        active?: boolean
        can_rescan?: boolean
        can_retry?: boolean
        has_last_good?: boolean
        mode?: string
    }
    transport?: string
    usb_device?: {
        bus?: string
        description?: string
        device?: string
        vid_pid?: string
    }
    workflow?: {
        conversion_id?: string
        message?: string
        status?: string
        type?: string
        updated_at?: string
    }
    vendor_firmware?: {
        hardware?: {
            generation?: string | null
            revision?: string | null
            configured_accelerometer?: string | null
            accelerometer_status?: string
            accelerometer_sources?: Array<{ type: string; section: string; file: string; line: number }>
        }
        available_versions?: Array<{
            firmware?: Record<string, unknown>
            label?: string
            version?: string
        }>
        dfu_available_versions?: Record<
            string,
            Array<{
                label?: string
                version?: string
            }>
        >
        can_to_usb?: {
            available_versions?: Array<{
                label?: string
                version?: string
            }>
        }
        current_version?: string
        manager?: string
        message?: string
        probe_version?: string
        protocol?: string
        selected?: {
            firmware?: {
                filename?: string
            }
            version?: string
        }
        status?: string
    }
}

interface McuUpdateManagerStatus {
    devices?: McuUpdateManagerDevice[]
    firmware_source?: {
        ref?: string
        repositories?: {
            active_source?: string
            default_project?: string
            sources?: Array<{ name: string; project?: string; available?: boolean; version?: string; branch?: string; full_head?: string; remote?: string; tracked_dirty?: boolean }>
            update_available?: boolean
            version_options?: FirmwareVersionOption[]
        }
    }
    preflight?: {
        katapult?: {
            available?: boolean
            message?: string
            status?: string
        }
    }
    profile_catalog?: Array<{
        id: string
        name?: string
        vendor?: string
        custom?: boolean
        supports_klipper?: boolean
        custom_template?: boolean
        chips?: string[]
        transports?: string[]
        supports_dfu?: boolean
        initial_flash?: { dfu_vid_pid?: string; boot_vid_pid?: string; physical_steps?: string[]; after_katapult_steps?: string[] }
        verification?: { ready: boolean; reasons: string[] }
        settings?: {
            klipper?: Record<string, string | number | boolean>
            katapult?: Record<string, string | number | boolean>
            initial_flash_method?: string
            update_method?: string
            sources?: string[]
        }
        targets?: Array<{
            communication: string
            kind: 'katapult' | 'klipper'
            label: string
            settings?: Record<string, string | number | boolean>
        }>
    }>
    discovery?: {
        phases?: Array<{ id?: string; status?: string }>
        scanned_at?: string
    }
    can_nodes?: Array<{ uuid?: string; application?: string }>
    serial_devices?: Array<{ name?: string }>
    summary?: {
        dfu?: number
        issues?: number
        needs_confirmation?: number
        ready?: number
        total?: number
    }
    status?: string
}

interface CustomProfileFields {
    name: string
    vendor: string
    family: string
    chip: string
    transport: string
    architecture: string
    processor: string
    clock_reference: string
    bootloader_offset: string
    communication: string
    can_rx_pin: string
    can_tx_pin: string
    usb_pins: string
    flash_method: string
    use_katapult: boolean
    application_start_offset: string
    bootloader_communication: string
    bootloader_clock_reference: string
    bootloader_can_rx_pin: string
    bootloader_can_tx_pin: string
    bootloader_usb_pins: string
    initial_flash_method: string
    dfu_vid_pid: string
}

interface CustomProcessorOptions {
    architecture: string
    chip: string
    chips: string[]
    offsets: string[]
    katapult_offsets: string[]
    clock_references: string[]
    communications: string[]
    can: string[]
    katapult_can: string[]
    bridge_can: string[]
}

function emptyCustomProfile(): CustomProfileFields {
    return {
        name: '', vendor: '', family: 'toolhead', chip: '', transport: 'can', architecture: 'stm32',
        processor: '', clock_reference: '8MHz crystal', bootloader_offset: '8KiB', communication: 'canbus',
        can_rx_pin: '', can_tx_pin: '', usb_pins: 'PA11/PA12', flash_method: 'can_katapult',
        use_katapult: true, application_start_offset: '8KiB', bootloader_communication: 'canbus',
        bootloader_clock_reference: '8MHz crystal', bootloader_can_rx_pin: '', bootloader_can_tx_pin: '',
        bootloader_usb_pins: 'PA11/PA12', initial_flash_method: 'dfu_util', dfu_vid_pid: '0483:df11',
    }
}

interface McuUpdateManagerCachedJob {
    phase?: string
    action?: string
    completed_at?: string | null
    device_id?: string | null
    error?: string | null
    job_id?: string
    started_at?: string
    result?: Record<string, unknown> | null
    status?: string
}

interface McuUpdateManagerOperationStatus {
    job?: McuUpdateManagerCachedJob | null
    operation?: McuUpdateManagerOperation | null
    status?: string
}

@Component({
    components: { Panel },
})
export default class McuUpdateManagerPanel extends Mixins(McuFrontendMixin) {
    @Prop({ type: Boolean, default: false }) readonly workspace!: boolean
    mdiCheck = mdiCheck
    mdiCloseThick = mdiCloseThick
    mdiProgressUpload = mdiProgressUpload
    mdiProgressQuestion = mdiProgressQuestion
    mdiAlertCircleOutline = mdiAlertCircleOutline
    mdiCheckCircle = mdiCheckCircle
    mdiCheckboxBlankCircleOutline = mdiCheckboxBlankCircleOutline
    mdiChevronDown = mdiChevronDown
    mdiChevronUp = mdiChevronUp
    mdiChip = mdiChip
    mdiContentCopy = mdiContentCopy
    mdiFileDocumentOutline = mdiFileDocumentOutline
    mdiDownload = mdiDownload
    mdiFlash = mdiFlash
    mdiHammerWrench = mdiHammerWrench
    mdiHistory = mdiHistory
    mdiProgressClock = mdiProgressClock
    mdiPlus = mdiPlus
    mdiPencil = mdiPencil
    mdiRadar = mdiRadar
    mdiShieldCheck = mdiShieldCheck
    mdiSourceBranch = mdiSourceBranch
    mdiSwapHorizontal = mdiSwapHorizontal
    mdiUsb = mdiUsb

    busy = false
    operationDialog = false
    operationDialogRunning = false
    operationDialogDevice = ''
    operationDialogPhase = ''
    operationDialogError = ''
    operationDialogWarning = ''
    operationDialogBuildLog = ''
    operationDialogFlashLog = ''
    operationDialogKind = ''
    operationDialogJobId = ''
    operationRecoveryRequired = false
    recoveryJobId = ''
    operationLogFollow = true
    confirmationDialog = false
    confirmationMessage = ''
    confirmationUnderstood = false
    confirmationResolver: ((confirmed: boolean) => void) | null = null
    legacyUpdatePhase = ''
    advancedMode = false
    updateAllDialog = false
    singleUpdateDialog = false
    singleUpdateConfirmed = false
    singleUpdateDeviceId = ''
    singleUpdateDeviceName = ''
    singleUpdateProfileId = ''
    singleUpdateProfileName = ''
    singleUpdateSettings: Array<{ label: string; value: string }> = []
    singleUpdateTarget = ''
    singleUpdatePlanToken = ''
    singleUpdateSourceCommit = ''
    singleUpdateKind: 'legacy' | 'aldis' | 'downgrade' = 'legacy'
    updateAllConfirmed = false
    pendingUpdateNames: string[] = []
    aldisHostVersion = ''
    busyAction = ''
    errorMessage = ''
    loaded = false
    loading = false
    progressRefreshTimer: number | null = null
    operationRefreshPromise: Promise<void> | null = null
    refreshPromise: Promise<void> | null = null
    expandedDeviceIds: Record<string, boolean> = {}
    expandedDeviceLogIds: Record<string, boolean> = {}
    selectedFirmwareRef = 'current'
    selectedCartographerFirmwareKeys: Record<string, string> = {}
    selectedDfuTargetKeys: Record<string, string> = {}
    selectedHardwareProfileIds: Record<string, string> = {}
    selectedArtifactRefs: Record<string, string> = {}
    customProfileDialog = false
    aldisMessage = ''
    aldisMcus: Array<{ name: string; state: string; message?: string; actions?: string[] }> = []
    aldisRunning = false
    aldisBlocker = ''
    aldisRunMessages: string[] = []
    aldisTimer: number | null = null
    customProfileSaving = false
    customProfileError = ''
    customHardwareOptionsError = ''
    customHardwareOptionsLoading = false
    customProfileTemplateId = ''
    editingCustomProfileId = ''
    customProfileDeviceId = ''
    customProfileFields: CustomProfileFields = emptyCustomProfile()
    customHardwareOptions: Record<string, CustomProcessorOptions> = {}
    customProfileTemplateRequestId = 0
    scanPhaseIndex = 0
    scanPhaseTimer: number | null = null
    status: McuUpdateManagerStatus | null = null
    deviceWizard = false
    wizardVendor = ''
    wizardProfileId = ''
    wizardDeviceId = ''
    wizardPreferredDeviceId = ''
    wizardTarget = ''
    wizardConfirmed = false
    wizardScanned = false
    wizardKatapultJobId = ''
    wizardKatapultFlashed = false
    wizardUsbSerial = ''

    get wizardUsbCandidates(): string[] {
        return (this.status?.serial_devices ?? []).map(item => item.name || '').filter(name => /^usb-katapult_[a-z0-9_-]+$/i.test(name))
    }

    async flashUsbApplication() {
        const serial = this.wizardUsbSerial
        const profile = this.wizardProfile
        if (!profile?.verification?.ready || !this.wizardUsbCandidates.includes(serial) || this.busy || this.loading || this.printerIsPrinting) return
        const settings = profile.settings?.klipper
        const summary = this.profileSettingsRows(settings).map(row => row.label + ': ' + row.value).join('\n')
        if (!await this.confirmAction('Flash ' + profile.name + ' via USB Katapult?\n' + serial + '\n\n' + summary)) return
        if (profile.id !== this.wizardProfileId || serial !== this.wizardUsbSerial || !this.wizardUsbCandidates.includes(serial) || this.busy || this.printerIsPrinting) return
        this.cancelDeviceWizard()
        await this.runRequest('dfu_flash', { id: serial }, { profile_id: profile.id, firmware_kind: 'klipper', communication: settings?.communication, usb_bootloader: serial })
    }

    get wizardVendors(): string[] {
        return [...new Set((this.status?.profile_catalog ?? []).filter((profile) => (profile.supports_dfu || profile.initial_flash?.physical_steps?.length) && profile.vendor).map((profile) => profile.vendor as string))].sort()
    }

    get wizardProfileOptions(): Array<{ label: string; value: string }> {
        return (this.status?.profile_catalog ?? []).filter((profile) => (profile.supports_dfu || profile.initial_flash?.physical_steps?.length) && profile.vendor === this.wizardVendor)
            .map((profile) => ({ label: this.hardwareProfileLabel(profile), value: profile.id }))
    }

    get wizardProfile() {
        return this.status?.profile_catalog?.find((profile) => profile.id === this.wizardProfileId)
    }

    get wizardProcessor(): string {
        const processor = this.wizardProfile?.settings?.klipper?.processor
        return typeof processor === 'string' ? processor.trim() : ''
    }

    get wizardSourceUrl(): string {
        const url = this.wizardProfile?.settings?.sources?.[0] || ''
        return /^https?:\/\//i.test(url) ? url : ''
    }

    get wizardDfuDevices(): Array<{ label: string; value: string }> {
        const expected = (this.wizardProfile?.initial_flash?.dfu_vid_pid || this.wizardProfile?.initial_flash?.boot_vid_pid)?.toLowerCase()
        if (!expected) return []
        return this.devices.filter((device) => this.isDfuDevice(device) && device.usb_device?.vid_pid?.toLowerCase() === expected)
            .map((device) => ({ label: device.display_id || device.id, value: device.id }))
    }

    get wizardTargets(): Array<{ label: string; value: string }> {
        return (this.wizardProfile?.targets ?? []).map((target) => ({ label: target.label, value: `${target.kind}:${target.communication}` }))
    }

    get wizardKatapultSettings(): Record<string, string | number | boolean> {
        return this.wizardSelectedTarget?.settings || { ...this.wizardProfile?.settings?.katapult, communication: this.wizardTarget.split(':')[1] || '' }
    }

    get wizardReconnectSteps(): string[] {
        if (!this.wizardTarget.startsWith('katapult:')) return []
        const transport = this.wizardTarget.split(':')[1]
        const steps = this.wizardProfile?.initial_flash?.after_katapult_steps
        if (steps?.length && transport === this.wizardProfile?.settings?.katapult?.communication) return steps
        return [
            'Disconnect USB and switch off separate board power before changing jumpers or cables.',
            'If you fitted a BOOT or BOOT0 jumper to enter DFU, remove it. If you used a BOOT or BOOTSEL button instead, release it.',
            'Set power and interface selection jumpers according to the guide for your board revision.',
            transport === 'usb' ? 'Reconnect USB, restore the required power and scan for USB Katapult.'
                : transport === 'canbus' ? 'Connect CAN, restore the required power and scan for CAN Katapult.'
                    : 'Reconnect the selected bootloader interface according to the board guide and restore power.',
        ]
    }

    get wizardSelectedTarget() {
        return this.wizardProfile?.targets?.find((target) => `${target.kind}:${target.communication}` === this.wizardTarget)
    }

    get wizardKlipperSettings(): Record<string, string | number | boolean> | undefined {
        return this.wizardSelectedTarget?.kind === 'klipper' ? this.wizardSelectedTarget.settings : this.wizardProfile?.settings?.klipper
    }

    get wizardKatapultNodes(): string[] {
        return (this.status?.can_nodes ?? []).filter((node) => ['katapult', 'canboot'].includes((node.application || '').toLowerCase()) && !!node.uuid)
            .map((node) => node.uuid as string)
    }

    get detectedDfuCount(): number {
        return this.devices.filter((device) => this.isDfuDevice(device) && device.usb_device?.vid_pid?.toLowerCase() !== '2e8a:0003').length
    }

    get detectedBootselCount(): number {
        return this.devices.filter((device) => this.isDfuDevice(device) && device.usb_device?.vid_pid?.toLowerCase() === '2e8a:0003').length
    }

    get wizardCanFlash(): boolean {
        return !!this.wizardProfile?.supports_dfu && this.wizardProfile.verification?.ready === true && !!this.wizardProcessor && this.wizardConfirmed &&
            this.wizardDfuDevices.some((device) => device.value === this.wizardDeviceId) &&
            this.wizardTargets.some((target) => target.value === this.wizardTarget) &&
            !this.busy && !this.loading && !this.printerIsPrinting
    }

    @Watch('wizardProfileId')
    onWizardProfileChanged() {
        this.wizardDeviceId = this.wizardDfuDevices.some((device) => device.value === this.wizardPreferredDeviceId) ? this.wizardPreferredDeviceId : ''
        this.wizardConfirmed = false
        this.selectSingleWizardOptions()
    }

    @Watch('wizardVendors')
    @Watch('wizardProfileOptions')
    @Watch('wizardTargets')
    @Watch('wizardDfuDevices')
    @Watch('wizardUsbCandidates')
    selectSingleWizardOptions() {
        if (!this.deviceWizard) return
        const choose = (current: string, values: string[]) =>
            values.includes(current) ? current : values.length === 1 ? values[0] : ''
        this.wizardVendor = choose(this.wizardVendor, this.wizardVendors)
        this.wizardProfileId = choose(this.wizardProfileId, this.wizardProfileOptions.map(item => item.value))
        this.wizardTarget = choose(this.wizardTarget, this.wizardTargets.map(item => item.value))
        this.wizardDeviceId = choose(this.wizardDeviceId, this.wizardDfuDevices.map(item => item.value))
        this.wizardUsbSerial = choose(this.wizardUsbSerial, this.wizardUsbCandidates)
    }

    @Watch('wizardTarget')
    @Watch('wizardDeviceId')
    onWizardSelectionChanged() {
        this.wizardConfirmed = false
    }

    openDeviceWizard(deviceId = '') {
        this.wizardUsbSerial = ''
        this.wizardKatapultJobId = ''
        this.wizardKatapultFlashed = false
        this.wizardVendor = ''
        this.wizardProfileId = ''
        this.wizardPreferredDeviceId = deviceId
        this.wizardDeviceId = deviceId
        this.wizardTarget = ''
        this.wizardConfirmed = false
        this.wizardScanned = !!deviceId
        this.deviceWizard = true
        this.selectSingleWizardOptions()
    }

    cancelDeviceWizard() {
        this.deviceWizard = false
        this.wizardKatapultJobId = ''
        this.wizardKatapultFlashed = false
    }

    async scanForWizard() {
        this.wizardUsbSerial = ''
        this.wizardDeviceId = ''
        this.wizardPreferredDeviceId = ''
        this.wizardScanned = false
        await this.refresh(true)
        this.wizardScanned = !this.errorMessage
        this.selectSingleWizardOptions()
    }

    async flashFromWizard() {
        if (!this.wizardCanFlash) return
        const device = this.devices.find((item) => item.id === this.wizardDeviceId)
        const profileId = this.wizardProfileId
        const target = this.wizardTarget.split(':')
        if (!device || target.length !== 2) return
        const confirmed = await this.confirmAction(`Flash ${this.wizardProfile?.name || profileId} (processor: ${this.wizardProcessor}, ${target[0]}, ${target[1]}) to ${device.display_id || device.id}?`)
        if (!confirmed || !this.wizardCanFlash || this.wizardProfileId !== profileId || this.wizardTarget !== target.join(':')) return
        this.wizardKatapultJobId = ''
        this.wizardKatapultFlashed = false
        this.deviceWizard = false
        await this.runRequest('dfu_flash', device, { profile_id: profileId, firmware_kind: target[0], communication: target[1] })
    }

    continueWizardAfterKatapult() {
        if (!this.wizardKatapultFlashed) return
        this.operationDialog = false
        this.wizardScanned = false
        this.deviceWizard = true
    }

    mounted() {
        void this.refresh()
    }

    beforeDestroy() {
        this.resolveConfirmation(false)
        this.stopProgressRefresh()
        this.stopScanProgress()
        if (this.aldisTimer !== null) window.clearTimeout(this.aldisTimer)
    }

    get devices(): McuUpdateManagerDevice[] {
        const devices = this.status?.devices ?? []
        if (!this.nativeFirmwareUpdates || this.advancedMode) return devices
        return devices.filter(device => {
            const state = this.aldisDevice(device)?.state
            return !device.config_source || !['current', 'update_available'].includes(state || '')
        })
    }

    confirmAction(message: string): Promise<boolean> {
        if (this.confirmationResolver) return Promise.resolve(false)
        this.confirmationMessage = message
        this.confirmationUnderstood = false
        this.confirmationDialog = true
        return new Promise((resolve) => { this.confirmationResolver = resolve })
    }

    resolveConfirmation(confirmed: boolean) {
        const resolve = this.confirmationResolver
        this.confirmationResolver = null
        this.confirmationDialog = false
        if (resolve) resolve(confirmed)
    }

    async acknowledgeRecovery() {
        if (!await this.confirmAction('Confirm that you inspected and recovered the interrupted device. This cancels the old job; it does not retry flashing.')) return
        try {
            await this.fetchApi('/machine/mcu-update-manager/acknowledge_recovery', {
                method: 'POST', headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ job_id: this.recoveryJobId, device_checked: true }),
            })
            this.operationRecoveryRequired = false
            await this.refreshOperation()
        } catch (error) {
            this.operationDialogError = this.formatError(error)
        }
    }

    get operationDialogText(): string {
        if (this.operationDialogKind === 'aldis') return this.aldisRunMessages.join('\n')
        return [this.operationDialogBuildLog && `Build log:\n${this.operationDialogBuildLog}`,
            this.operationDialogFlashLog && `Flash log:\n${this.operationDialogFlashLog}`].filter(Boolean).join('\n\n')
    }

    @Watch('operationDialogText')
    onOperationLogChanged() {
        if (!this.operationLogFollow || !this.operationDialog) return
        this.$nextTick(() => {
            const log = this.$refs.operationLog as HTMLElement | undefined
            if (log && this.operationLogFollow) log.scrollTop = log.scrollHeight
        })
    }

    onOperationLogScroll(event: Event) {
        const log = event.target as HTMLElement
        this.operationLogFollow = log.scrollHeight - log.scrollTop - log.clientHeight < 32
    }

    openOperationDialog(device: string, kind: string) {
        this.operationDialogDevice = device
        this.operationDialogKind = kind
        this.operationDialogPhase = 'Preparing'
        this.operationDialogError = ''
        this.operationDialogWarning = ''
        this.operationDialogBuildLog = ''
        this.operationDialogFlashLog = ''
        this.operationDialogJobId = ''
        this.operationLogFollow = true
        this.operationDialogRunning = true
        this.operationDialog = true
    }

    get customProfileTemplates(): Array<{ label: string; value: string }> {
        return (this.status?.profile_catalog ?? []).filter((profile) => profile.custom_template).map((profile) => ({
            label: `${profile.custom ? 'Custom | ' : ''}${profile.name ?? profile.id}${profile.supports_klipper ? '' : ' (needs hardware settings)'}`,
            value: profile.id,
        }))
    }

    get customProcessorOptions(): string[] {
        return Object.keys(this.customHardwareOptions).filter((name) =>
            this.customHardwareOptions[name].architecture === this.customProfileFields.architecture)
    }

    get customProcessor(): CustomProcessorOptions | null {
        return this.customHardwareOptions[this.customProfileFields.processor] ?? null
    }

    get customCanPinOptions(): string[] {
        return this.customProfileFields.communication === 'usb_to_canbus_bridge'
            ? this.customProcessor?.bridge_can ?? [] : this.customProcessor?.can ?? []
    }

    get customCanPinChoices(): Array<{ label: string; value: string }> {
        return this.customCanPinOptions.map((pair) => ({ label: `CAN bus (on ${pair})`, value: pair }))
    }

    get customCommunicationChoices(): Array<{ label: string; value: string }> {
        const options = this.customProcessor
        if (!options) return []
        const rp2040 = options.architecture === 'rp2040'
        return [
            ...(options.communications.includes('usb') ? [{ label: rp2040 ? 'USB' : 'USB (on PA11/PA12)', value: 'usb' }] : []),
            ...(options.communications.includes('canbus') ? options.can.map((pair) => ({
                label: `CAN bus (on ${pair})`, value: `canbus:${pair}`,
            })) : []),
            ...(options.communications.includes('usb_to_canbus_bridge') ? [{
                label: rp2040 ? 'USB to CAN bus bridge' : 'USB to CAN bus bridge (USB on PA11/PA12)',
                value: 'usb_to_canbus_bridge',
            }] : []),
        ]
    }

    get customCommunicationChoice(): string {
        return this.customProfileFields.communication === 'canbus'
            ? (this.customCanPins ? `canbus:${this.customCanPins}` : '')
            : this.customProfileFields.communication
    }

    set customCommunicationChoice(value: string) {
        const pair = value.startsWith('canbus:') ? value.slice('canbus:'.length) : ''
        const communication = pair ? 'canbus' : value
        if (this.customProfileFields.communication !== communication) {
            this.customProfileFields.communication = communication
            this.customCommunicationChanged()
        }
        if (pair) this.customCanPins = pair
    }

    get customKatapultCommunicationChoices(): Array<{ label: string; value: string }> {
        const options = this.customProcessor
        if (!options) return []
        if (options.architecture === 'rp2040') return [{ label: 'USB', value: 'usb' }]
        return [
            { label: 'USB (on PA11/PA12)', value: 'usb' },
            ...options.katapult_can.map((pair) => ({ label: `CAN bus (on ${pair})`, value: `canbus:${pair}` })),
        ]
    }

    get customKatapultCommunicationChoice(): string {
        return this.customProfileFields.bootloader_communication === 'canbus'
            ? (this.customKatapultCanPins ? `canbus:${this.customKatapultCanPins}` : '')
            : this.customProfileFields.bootloader_communication
    }

    set customKatapultCommunicationChoice(value: string) {
        const pair = value.startsWith('canbus:') ? value.slice('canbus:'.length) : ''
        const communication = pair ? 'canbus' : value
        if (this.customProfileFields.bootloader_communication !== communication) {
            this.customProfileFields.bootloader_communication = communication
            this.customKatapultCommunicationChanged()
        }
        if (pair) this.customKatapultCanPins = pair
    }

    get customBootloaderOffsets(): string[] {
        return this.customProfileFields.use_katapult
            ? this.customProcessor?.katapult_offsets ?? [] : this.customProcessor?.offsets ?? []
    }

    get customCanPins(): string {
        return this.customProfileFields.can_rx_pin && this.customProfileFields.can_tx_pin
            ? `${this.customProfileFields.can_rx_pin}/${this.customProfileFields.can_tx_pin}` : ''
    }

    set customCanPins(value: string) {
        const [rx, tx] = value ? value.split('/') : ['', '']
        this.customProfileFields.can_rx_pin = rx
        this.customProfileFields.can_tx_pin = tx
    }

    get customKatapultCanPins(): string {
        return this.customProfileFields.bootloader_can_rx_pin && this.customProfileFields.bootloader_can_tx_pin
            ? `${this.customProfileFields.bootloader_can_rx_pin}/${this.customProfileFields.bootloader_can_tx_pin}` : ''
    }

    set customKatapultCanPins(value: string) {
        const [rx, tx] = value ? value.split('/') : ['', '']
        this.customProfileFields.bootloader_can_rx_pin = rx
        this.customProfileFields.bootloader_can_tx_pin = tx
    }

    get customFlashMethods(): string[] {
        return this.customProfileFields.transport === 'usb'
            ? ['klipper_make_flash_usb', 'usb_make_flash', 'pending_verified_profile']
            : ['can_katapult', 'usb_katapult_or_make_flash', 'pending_verified_profile']
    }

    customArchitectureChanged() {
        this.customProfileFields.processor = ''
        this.customProfileFields.chip = ''
        this.customProfileFields.clock_reference = ''
        this.customProfileFields.bootloader_clock_reference = ''
        this.customProfileFields.bootloader_offset = ''
        this.customProfileFields.communication = 'usb'
        this.customProfileFields.bootloader_communication = 'usb'
        this.customProfileFields.usb_pins = this.customProfileFields.architecture === 'stm32' ? 'PA11/PA12' : ''
        this.customProfileFields.bootloader_usb_pins = this.customProfileFields.usb_pins
        this.customCommunicationChanged()
        this.customProfileFields.initial_flash_method = this.customProfileFields.architecture === 'rp2040'
            ? 'rp2040_bootsel_make_flash' : 'dfu_util'
    }

    customProcessorChanged() {
        const options = this.customProcessor
        if (!options) return
        this.customProfileFields.chip = options.chip
        if (!this.customBootloaderOffsets.includes(this.customProfileFields.bootloader_offset))
            this.customProfileFields.bootloader_offset = this.customBootloaderOffsets[0] ?? ''
        if (!options.clock_references.includes(this.customProfileFields.clock_reference))
            this.customProfileFields.clock_reference = options.clock_references[0] ?? ''
        if (!options.clock_references.includes(this.customProfileFields.bootloader_clock_reference))
            this.customProfileFields.bootloader_clock_reference = options.clock_references[0] ?? ''
        if (!options.communications.includes(this.customProfileFields.communication))
            this.customProfileFields.communication = options.communications[0]
        if (options.architecture === 'rp2040') this.customProfileFields.bootloader_communication = 'usb'
        if (!options.katapult_can.includes(this.customKatapultCanPins)) this.customKatapultCanPins = ''
        this.customCommunicationChanged()
        this.customOffsetChanged()
    }

    customCommunicationChanged() {
        const fields = this.customProfileFields
        fields.transport = fields.communication === 'usb' ? 'usb' : 'can'
        fields.flash_method = fields.transport === 'usb' ? 'klipper_make_flash_usb' : 'can_katapult'
        if (!this.customCanPinOptions.includes(this.customCanPins)) this.customCanPins = ''
        if (fields.communication !== 'canbus') fields.usb_pins = fields.architecture === 'stm32' ? 'PA11/PA12' : ''
    }

    customOffsetChanged() {
        this.customProfileFields.application_start_offset = this.customProfileFields.bootloader_offset
        if (this.customProfileFields.bootloader_offset === 'No bootloader')
            this.customProfileFields.use_katapult = false
    }

    customKatapultChanged() {
        if (!this.customBootloaderOffsets.includes(this.customProfileFields.bootloader_offset))
            this.customProfileFields.bootloader_offset = this.customBootloaderOffsets[0] ?? ''
        this.customOffsetChanged()
    }

    customKatapultCommunicationChanged() {
        if (this.customProfileFields.bootloader_communication === 'usb')
            this.customProfileFields.bootloader_usb_pins = 'PA11/PA12'
        else if (!this.customProcessor?.katapult_can.includes(this.customKatapultCanPins)) this.customKatapultCanPins = ''
    }

    get versionOptions(): FirmwareVersionOption[] {
        return (this.status?.firmware_source?.repositories?.version_options ?? []).filter((option) => {
            return option.available !== false || option.value !== 'previous_artifact'
        })
    }

    get groupedVersionOptions(): Array<FirmwareVersionOption | { header: string }> {
        const groups: Array<FirmwareVersionOption | { header: string }> = []
        for (const [kinds, title] of [
            [['current', 'branch'], 'Current and branch'],
            [['commit'], 'Recent changes'],
            [['tag'], 'Release versions'],
        ] as Array<[string[], string]>) {
            const options = this.versionOptions.filter((option) => kinds.includes(option.kind))
            if (options.length) groups.push({ header: title }, ...options)
        }
        return groups
    }

    get updateAvailable(): boolean {
        return this.status?.firmware_source?.repositories?.update_available ?? false
    }

    get firmwareSummary(): string {
        if (!this.versionOptions.length) return this.$t('Machine.McuUpdateManagerPanel.NoVersions').toString()
        if (this.updateAvailable) return this.$t('Machine.McuUpdateManagerPanel.UpdateAvailable').toString()

        return this.$t('Machine.McuUpdateManagerPanel.UpToDate').toString()
    }

    get lastScanText(): string {
        const value = this.status?.discovery?.scanned_at
        if (!value) return this.$t('Machine.McuUpdateManagerPanel.NeverScanned').toString()
        return this.$t('Machine.McuUpdateManagerPanel.LastScan', {
            time: new Date(value).toLocaleString(),
        }).toString()
    }

    get scanPhaseLabel(): string {
        const keys = ['ScanPrinterCfg', 'ScanUsb', 'ScanDfu', 'ScanCan', 'ScanRuntime']
        return this.$t(
            `Machine.McuUpdateManagerPanel.${keys[Math.min(this.scanPhaseIndex, keys.length - 1)]}`
        ).toString()
    }

    get canSwitchFirmwareRef(): boolean {
        return !!this.selectedFirmwareRef && !['current', 'previous_artifact'].includes(this.selectedFirmwareRef)
    }

    transportColor(transport?: string): string {
        if ((transport ?? '').toLowerCase() === 'can') return 'primary'
        if ((transport ?? '').toLowerCase() === 'usb') return 'info'
        if ((transport ?? '').toLowerCase() === 'dfu') return 'warning'

        return 'grey'
    }

    confirmationLabel(device: McuUpdateManagerDevice): string {
        if (device.confirmation_status === 'confirmed')
            return this.$t('Machine.McuUpdateManagerPanel.Confirmed').toString()

        return this.$t('Machine.McuUpdateManagerPanel.NeedsConfirmation').toString()
    }

    isDeviceExpanded(device: McuUpdateManagerDevice): boolean {
        return !!this.expandedDeviceIds[device.id] || this.busyAction.startsWith(`${device.id}:`)
    }

    toggleDeviceExpanded(device: McuUpdateManagerDevice) {
        this.$set(this.expandedDeviceIds, device.id, !this.isDeviceExpanded(device))
    }

    isDeviceLogExpanded(device: McuUpdateManagerDevice): boolean {
        return !!this.expandedDeviceLogIds[device.id]
    }

    shouldShowDeviceLog(device: McuUpdateManagerDevice): boolean {
        return this.isDeviceLogExpanded(device) || this.busyAction.startsWith(`${device.id}:`)
    }

    toggleDeviceLog(device: McuUpdateManagerDevice) {
        this.$set(this.expandedDeviceLogIds, device.id, !this.isDeviceLogExpanded(device))
    }

    deviceProfileName(device: McuUpdateManagerDevice): string {
        if (device.confirmed_profile) return device.confirmed_profile
        if (this.isDfuDevice(device)) return ''

        return this.recommendedProfile(device)?.name ?? this.recommendedProfile(device)?.id ?? ''
    }

    recommendedProfile(device: McuUpdateManagerDevice): McuUpdateManagerProfileMatch | null {
        if (this.isDfuDevice(device)) return null
        return device.likely_profiles?.find((match) => {
            const profile = this.status?.profile_catalog?.find((item) => item.id === match.id)
            return !!profile && (this.isCartographer(device) ? this.isCartographerProfile(profile) :
                !this.isCartographerProfile(profile) && profile.verification?.ready !== false)
        }) ?? null
    }

    profileConfidence(device: McuUpdateManagerDevice): { color: string; label: string } | null {
        const profile = this.recommendedProfile(device)
        if (!profile?.score) return null
        if (profile.score >= 90)
            return { color: 'success', label: this.$t('Machine.McuUpdateManagerPanel.ConfidenceHigh').toString() }
        if (profile.score >= 60)
            return { color: 'warning', label: this.$t('Machine.McuUpdateManagerPanel.ConfidenceMedium').toString() }
        return { color: 'error', label: this.$t('Machine.McuUpdateManagerPanel.ConfidenceLow').toString() }
    }

    profileReasonLabel(reason: string): string {
        const keys: Record<string, string> = {
            chip: 'ReasonChip',
            transport: 'ReasonTransport',
            mcu_name_hint: 'ReasonName',
            printer_cfg_pins: 'ReasonPins',
            custom_fallback: 'ReasonFallback',
            user_selection_required: 'ReasonManual',
        }
        return this.$t(`Machine.McuUpdateManagerPanel.${keys[reason] ?? 'ReasonOther'}`).toString()
    }

    artifactHistoryOptions(device: McuUpdateManagerDevice): Array<{ disabled: boolean; text: string; value: string }> {
        return (device.artifact_history ?? []).map((artifact) => ({
            disabled: artifact.exists === false || !artifact.ref,
            text: `${artifact.kind === 'last_good' ? this.$t('Machine.McuUpdateManagerPanel.LastKnownGood') : artifact.label}${
                artifact.created_at ? ` - ${new Date(artifact.created_at).toLocaleString()}` : ''
            }`,
            value: artifact.ref ?? '',
        }))
    }

    selectedArtifactRef(device: McuUpdateManagerDevice): string {
        return this.selectedArtifactRefs[device.id] ?? ''
    }

    setSelectedArtifactRef(device: McuUpdateManagerDevice, value: string) {
        this.$set(this.selectedArtifactRefs, device.id, value)
    }

    async flashSelectedArtifact(device: McuUpdateManagerDevice) {
        const firmwareRef = this.selectedArtifactRef(device)
        if (!firmwareRef) return
        if (!(await this.confirmAction(this.flashConfirmationText(device, firmwareRef)))) return
        await this.runRequest('flash', device, { firmware_ref: firmwareRef })
    }

    flashConfirmationText(device: McuUpdateManagerDevice, firmwareRef = this.selectedFirmwareRef): string {
        const artifact = (device.artifact_history ?? []).find((item) => item.ref === firmwareRef)
        return this.$t('Machine.McuUpdateManagerPanel.FlashSummary', {
            artifact: artifact?.label ?? device.firmware_state?.artifact_version ?? firmwareRef,
            current: device.firmware_version ?? this.$t('Machine.McuUpdateManagerPanel.UnknownVersion'),
            identity: device.canbus_uuid ?? device.serial ?? device.display_id ?? '-',
            name: device.name ?? device.id,
            profile: device.confirmed_profile ?? this.$t('Machine.McuUpdateManagerPanel.UnknownProfile'),
            transport: (device.transport ?? 'unknown').toUpperCase(),
        }).toString()
    }

    async copyPrinterCfg(device: McuUpdateManagerDevice) {
        if (!device.printer_cfg_snippet) return
        if (navigator.clipboard && window.isSecureContext) {
            await navigator.clipboard.writeText(device.printer_cfg_snippet)
        } else {
            const textarea = document.createElement('textarea')
            textarea.value = device.printer_cfg_snippet
            textarea.style.position = 'fixed'
            textarea.style.opacity = '0'
            document.body.appendChild(textarea)
            textarea.select()
            document.execCommand('copy')
            textarea.remove()
        }
        this.mcuToast('success', this.$t('Machine.McuUpdateManagerPanel.ConfigCopied').toString())
    }

    async downloadDeviceLog(device: McuUpdateManagerDevice) {
        try {
            const query = new URLSearchParams({ device_id: device.id })
            const result = await this.fetchApi<{ content: string; filename: string }>(
                `/machine/mcu-update-manager/log?${query.toString()}`
            )
            const url = URL.createObjectURL(new Blob([result.content], { type: 'text/plain;charset=utf-8' }))
            const link = document.createElement('a')
            link.href = url
            link.download = `${device.id}-${result.filename}`
            link.click()
            URL.revokeObjectURL(url)
        } catch (error) {
            this.errorMessage = error instanceof Error ? error.message : String(error)
        }
    }

    retryRecovery(device: McuUpdateManagerDevice) {
        if (device.artifact?.exists && device.actions?.can_flash) return this.flashDevice(device)
        return this.runDeviceAction('build', device)
    }

    recoveryText(device: McuUpdateManagerDevice): string {
        const key =
            device.recovery?.mode === 'dfu'
                ? 'RecoveryDfu'
                : device.recovery?.mode === 'usb'
                  ? 'RecoveryUsb'
                  : 'RecoveryCan'
        return this.$t(`Machine.McuUpdateManagerPanel.${key}`).toString()
    }

    dfuGuideSteps(device: McuUpdateManagerDevice): Array<{ key: string; label: string; state: string }> {
        const profileSelected = !!this.selectedHardwareProfile(device)
        const profileConfirmed = profileSelected && this.selectedHardwareProfile(device) === device.confirmed_profile
        const targetSelected = !!this.selectedDfuTarget(device)
        return [
            {
                key: 'detect',
                label: this.$t('Machine.McuUpdateManagerPanel.DfuStepDetected').toString(),
                state: 'done',
            },
            {
                key: 'profile',
                label: this.$t('Machine.McuUpdateManagerPanel.DfuStepProfile').toString(),
                state: profileConfirmed ? 'done' : profileSelected ? 'active' : 'pending',
            },
            {
                key: 'target',
                label: this.$t('Machine.McuUpdateManagerPanel.DfuStepTarget').toString(),
                state: targetSelected ? 'done' : profileConfirmed ? 'active' : 'pending',
            },
            {
                key: 'flash',
                label: this.$t('Machine.McuUpdateManagerPanel.DfuStepFlash').toString(),
                state: busyKey(this.busyAction, device.id, 'dfu_flash')
                    ? 'running'
                    : targetSelected
                      ? 'active'
                      : 'pending',
            },
        ]
    }

    canSelectHardwareProfile(device: McuUpdateManagerDevice): boolean {
        return !this.isCartographer(device) && this.hardwareProfileOptions(device).length > 0
    }

    hardwareProfileOptions(device: McuUpdateManagerDevice): Array<{ label: string; value: string }> {
        return (this.status?.profile_catalog ?? [])
            .filter((profile) => this.isCartographer(device) ? this.isCartographerProfile(profile) : !this.isCartographerProfile(profile))
            // Source-only catalog records are not build profiles. Keep a saved selection visible for repair.
            .filter((profile) => this.isCartographerProfile(profile) || profile.verification?.ready !== false ||
                !!(profile.settings?.klipper?.architecture && profile.settings.klipper.processor && profile.settings.klipper.communication) ||
                profile.id === device.confirmed_profile || profile.id === this.selectedHardwareProfileIds[device.id])
            .filter((profile) => !this.isDfuDevice(device) || profile.supports_dfu)
            .filter((profile) => !device.detected_chip || !profile.chips?.length ||
                profile.chips.some((chip) => chip.toLowerCase() === device.detected_chip?.toLowerCase()))
            .filter((profile) => this.isDfuDevice(device) || !device.transport || !profile.transports?.length ||
                profile.transports.includes(device.transport))
            .map((profile) => ({
                label: this.hardwareProfileLabel(profile),
                value: profile.id,
            }))
    }

    hardwareProfileLabel(profile: NonNullable<McuUpdateManagerStatus['profile_catalog']>[number]): string {
        const name = profile.name || profile.id
        const settings = profile.settings?.klipper
        const processor = typeof settings?.processor === 'string' ? settings.processor : ''
        const modes: Record<string, string> = { usb: 'USB', canbus: 'CAN', usb_to_canbus_bridge: 'USB-CAN bridge' }
        const communication = typeof settings?.communication === 'string' ? settings.communication : ''
        const mode = modes[communication] || communication
        const details = [processor, mode].filter((value) => value && !name.toLowerCase().includes(value.toLowerCase()))
        return `${profile.custom ? 'Custom | ' : ''}${name}${details.length ? ` · ${details.join(' · ')}` : ''}${this.isCartographerProfile(profile) ? ' · Vendor firmware' : profile.verification?.ready === false ? ' (needs build settings)' : ''}`
    }

    isCartographerProfile(profile: NonNullable<McuUpdateManagerStatus['profile_catalog']>[number]): boolean {
        return profile.settings?.update_method === 'cartographer_prebuilt_bin'
    }

    canConfirmHardwareProfile(device: McuUpdateManagerDevice): boolean {
        const profile = this.selectedCatalogProfile(device)
        return !this.isDfuDevice(device) && !!profile &&
            this.hardwareProfileOptions(device).some((option) => option.value === profile.id) &&
            (this.isCartographer(device) ? this.isCartographerProfile(profile) : profile.verification?.ready === true)
    }

    selectedCatalogProfile(device: McuUpdateManagerDevice) {
        return this.status?.profile_catalog?.find((item) => item.id === this.selectedHardwareProfile(device))
    }

    profileSettingsRows(config?: Record<string, string | number | boolean>): Array<{ label: string; value: string }> {
        const fields: Array<[string, string]> = [
            ['architecture', 'Architecture'], ['processor', 'Processor'],
            ['clock_reference', 'Clock reference'], ['bootloader_offset', 'Bootloader offset'],
            ['application_start_offset', 'Application offset'], ['communication', 'Communication'],
            ['usb_pins', 'USB pins'], ['can_bitrate', 'CAN bitrate (build setting)'],
            ['gpio_pins_on_startup', 'Startup GPIO'], ['status_led_pin', 'Status LED'],
            ['support_double_click_reset', 'Double-click reset'],
        ]
        if (!config || !Object.keys(config).length) return [{ label: 'Configuration', value: 'Not specified' }]
        const rows = fields.filter(([key]) => config[key] !== undefined && config[key] !== '')
            .map(([key, label]) => ({ label, value: key === 'can_bitrate' && String(config[key]).includes('{{') ? 'Unknown' : String(config[key]) }))
        const rx = config.can_rx_pin ?? config.can_rx_gpio
        const tx = config.can_tx_pin ?? config.can_tx_gpio
        if (rx && tx) {
            const index = rows.findIndex((row) => row.label === 'USB pins')
            rows.splice(index < 0 ? rows.length : index, 0, {
                label: 'CAN bus interface (RX/TX)', value: `${rx}/${tx}`,
            })
        }
        return rows
    }

    selectedProfileIsCustom(device: McuUpdateManagerDevice): boolean {
        return !!this.status?.profile_catalog?.find(
            (item) => item.id === this.selectedHardwareProfile(device)
        )?.custom
    }

    async openCustomProfile(profileId = '', edit = false, deviceId = '') {
        this.customProfileDialog = true
        this.customProfileError = ''
        this.customProfileDeviceId = deviceId
        this.editingCustomProfileId = edit ? profileId : ''
        this.customProfileTemplateId = edit ? '' : profileId
        this.customProfileFields = emptyCustomProfile()
        this.customHardwareOptions = {}
        await this.loadCustomHardwareOptions()
    }

    async loadCustomHardwareOptions() {
        this.customHardwareOptionsLoading = true
        this.customHardwareOptionsError = ''
        try {
            const options = await this.fetchApi<{ processors: Record<string, CustomProcessorOptions> }>(
                '/machine/mcu-update-manager/profile/options'
            )
            if (!options?.processors || !Object.keys(options.processors).length)
                throw new Error('The backend returned no processor options.')
            this.customHardwareOptions = options.processors
            const profileId = this.editingCustomProfileId || this.customProfileTemplateId
            if (profileId && !this.customProfileFields.processor)
                await this.loadCustomProfileTemplate(profileId)
        } catch (error) {
            this.customHardwareOptions = {}
            this.customHardwareOptionsError = this.formatError(error)
        } finally {
            this.customHardwareOptionsLoading = false
        }
    }

    async loadCustomProfileTemplate(profileId: string) {
        const requestId = ++this.customProfileTemplateRequestId
        if (!profileId) {
            this.customProfileFields = emptyCustomProfile()
            return
        }
        try {
            const detail = await this.fetchApi<{ fields: Partial<CustomProfileFields> }>(
                `/machine/mcu-update-manager/profile?profile_id=${encodeURIComponent(profileId)}`
            )
            if (requestId !== this.customProfileTemplateRequestId) return
            this.customProfileFields = {
                ...emptyCustomProfile(), ...detail.fields,
                name: this.editingCustomProfileId ? detail.fields.name ?? '' : `${detail.fields.name ?? profileId} Custom`,
            }
            this.customProfileError = ''
        } catch (error) {
            this.customProfileError = this.formatError(error)
            this.customProfileFields = emptyCustomProfile()
        }
    }

    async saveCustomProfile() {
        this.customProfileSaving = true
        this.customProfileError = ''
        try {
            const result = await this.fetchApi<{ profile: { id: string } }>(
                '/machine/mcu-update-manager/profile/save', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        fields_json: JSON.stringify(this.customProfileFields),
                        template_id: this.customProfileTemplateId,
                        profile_id: this.editingCustomProfileId,
                    }),
                }
            )
            this.customProfileDialog = false
            await this.refresh()
            if (this.customProfileDeviceId) {
                this.$set(this.selectedHardwareProfileIds, this.customProfileDeviceId, result.profile.id)
            } else if (this.deviceWizard) {
                const profile = this.status?.profile_catalog?.find((item) => item.id === result.profile.id)
                this.wizardVendor = profile?.vendor || ''
                this.wizardProfileId = result.profile.id
                this.wizardTarget = ''
                this.wizardScanned = false
            }
        } catch (error) {
            this.customProfileError = this.formatError(error)
        } finally {
            this.customProfileSaving = false
        }
    }

    selectedHardwareProfile(device: McuUpdateManagerDevice): string {
        if (this.isDfuDevice(device)) {
            return this.selectedHardwareProfileIds[device.id] ?? device.confirmed_profile ?? ''
        }
        return (
            this.selectedHardwareProfileIds[device.id] ??
            device.confirmed_profile ??
            this.recommendedProfile(device)?.id ??
            ''
        )
    }

    setSelectedHardwareProfile(device: McuUpdateManagerDevice, profileId: string) {
        this.$set(this.selectedHardwareProfileIds, device.id, profileId)
        if (this.isDfuDevice(device)) this.$delete(this.selectedDfuTargetKeys, device.id)
    }

    dfuTargetOptions(device: McuUpdateManagerDevice): Array<{ label: string; value: string }> {
        const profileId = this.selectedHardwareProfile(device)
        const profile = this.status?.profile_catalog?.find((item) => item.id === profileId)
        return (profile?.targets ?? []).map((target) => ({
            label: target.label,
            value: `${target.kind}:${target.communication}`,
        }))
    }

    selectedDfuTargetKey(device: McuUpdateManagerDevice): string {
        const selected = this.selectedDfuTargetKeys[device.id]
        if (selected) return selected

        const options = this.dfuTargetOptions(device)
        return options.length === 1 ? options[0].value : ''
    }

    setDfuTarget(device: McuUpdateManagerDevice, value: string) {
        this.$set(this.selectedDfuTargetKeys, device.id, value)
    }

    selectedDfuTarget(device: McuUpdateManagerDevice): { communication: string; kind: 'katapult' | 'klipper' } | null {
        const value = this.selectedDfuTargetKey(device)
        if (!value) return null
        const [kind, communication] = value.split(':')
        if (!communication || !['katapult', 'klipper'].includes(kind)) return null
        return { communication, kind: kind as 'katapult' | 'klipper' }
    }

    canFlashDfu(device: McuUpdateManagerDevice): boolean {
        return (
            !!device.confirmed_profile &&
            device.confirmed_profile === this.selectedHardwareProfile(device) &&
            !!this.selectedDfuTarget(device)
        )
    }

    async flashDfu(device: McuUpdateManagerDevice) {
        const target = this.selectedDfuTarget(device)
        if (!target || !device.confirmed_profile) return
        const confirmed = await this.confirmAction(
            this.$t('Machine.McuUpdateManagerPanel.DfuFlashQuestion', {
                target: this.dfuTargetOptions(device).find(
                    (item) => item.value === `${target.kind}:${target.communication}`
                )?.label,
            }).toString()
        )
        if (!confirmed) return
        await this.runRequest('dfu_flash', device, {
            communication: target.communication,
            firmware_kind: target.kind,
            profile_id: device.confirmed_profile,
        })
    }

    recommendationText(device: McuUpdateManagerDevice): string {
        const profile = this.recommendedProfile(device)
        const profileName = profile?.name ?? profile?.id ?? this.$t('Machine.McuUpdateManagerPanel.UnknownProfile')

        return this.$t('Machine.McuUpdateManagerPanel.RecommendProfile', { profile: profileName }).toString()
    }

    artifactText(device: McuUpdateManagerDevice): string {
        const artifact = device.artifact
        const profile =
            artifact?.profile?.name ?? artifact?.profile?.id ?? this.$t('Machine.McuUpdateManagerPanel.UnknownProfile')
        const size = artifact?.size
            ? `${Math.round(artifact.size / 1024)} KiB`
            : this.$t('Machine.McuUpdateManagerPanel.UnknownSize')

        return this.$t('Machine.McuUpdateManagerPanel.ArtifactReady', { profile, size }).toString()
    }

    firmwareStateAlertType(device: McuUpdateManagerDevice): string {
        if (device.firmware_state?.already_matching) return 'success'
        if (device.firmware_state?.needs_build) return 'warning'
        if (device.firmware_state?.needs_flash) return 'info'

        return 'info'
    }

    firmwareStateText(device: McuUpdateManagerDevice): string {
        const state = device.firmware_state
        if (!state) return ''
        if (state.already_matching) {
            return this.$t('Machine.McuUpdateManagerPanel.FirmwareAlreadyMatching', {
                version: state.runtime_version ?? this.$t('Machine.McuUpdateManagerPanel.UnknownVersion'),
            }).toString()
        }
        if (state.needs_build) return this.$t('Machine.McuUpdateManagerPanel.FirmwareNeedsBuild').toString()
        if (state.needs_flash) {
            return this.$t('Machine.McuUpdateManagerPanel.FirmwareNeedsFlash', {
                runtime: state.runtime_version ?? this.$t('Machine.McuUpdateManagerPanel.UnknownVersion'),
                artifact: state.artifact_version ?? this.$t('Machine.McuUpdateManagerPanel.UnknownVersion'),
            }).toString()
        }
        if (state.artifact_ready) return this.$t('Machine.McuUpdateManagerPanel.FirmwareArtifactReady').toString()

        return this.$t('Machine.McuUpdateManagerPanel.FirmwareStateUnknown').toString()
    }

    isCartographer(device: McuUpdateManagerDevice): boolean {
        return device.vendor_firmware?.manager === 'cartographer'
    }

    isDfuDevice(device: McuUpdateManagerDevice): boolean {
        return (device.transport ?? '').toLowerCase() === 'dfu'
    }

    isCartographerUsb(device: McuUpdateManagerDevice): boolean {
        return this.isCartographer(device) && (device.transport ?? '').toLowerCase() === 'usb'
    }

    isCartographerCan(device: McuUpdateManagerDevice): boolean {
        return this.isCartographer(device) && (device.transport ?? '').toLowerCase() === 'can'
    }

    isCartographerPendingCan(device: McuUpdateManagerDevice): boolean {
        return this.isCartographer(device) && (device.transport ?? '').toLowerCase() === 'pending_can'
    }

    isCartographerDfu(device: McuUpdateManagerDevice): boolean {
        return this.isCartographer(device) && (device.transport ?? '').toLowerCase() === 'dfu'
    }

    isCartographerFlashing(device: McuUpdateManagerDevice): boolean {
        return (
            busyKey(this.busyAction, device.id, 'cartographer_usb_to_can') ||
            busyKey(this.busyAction, device.id, 'cartographer_flash') ||
            busyKey(this.busyAction, device.id, 'cartographer_dfu_flash')
        )
    }

    activeCartographerWorkflowSteps(
        device: McuUpdateManagerDevice
    ): Array<{ key: string; label: string; state: string }> {
        if (!this.isCartographerFlashing(device) && !this.isCartographerPendingCan(device)) return []

        return this.cartographerWorkflowSteps(device)
    }

    activeStandardWorkflowSteps(device: McuUpdateManagerDevice): Array<{ key: string; label: string; state: string }> {
        if (busyKey(this.busyAction, device.id, 'build'))
            return this.operationWorkflowSteps(device) || this.standardBuildWorkflowSteps()
        if (busyKey(this.busyAction, device.id, 'flash'))
            return this.operationWorkflowSteps(device) || this.standardFlashWorkflowSteps(device)
        if (busyKey(this.busyAction, device.id, 'verify')) return this.standardVerifyWorkflowSteps()

        return []
    }

    operationWorkflowSteps(
        device: McuUpdateManagerDevice
    ): Array<{ key: string; label: string; state: string }> | null {
        const steps = device.last_operation?.steps ?? []
        if (!steps.length) return null

        return steps.map((step) => ({
            key: step.id ?? step.label ?? 'step',
            label: step.label ?? step.id ?? 'Step',
            state: this.operationStepState(step.status),
        }))
    }

    operationStepState(status?: string): string {
        if (status === 'done') return 'done'
        if (status === 'running') return 'running'
        if (status === 'failed') return 'failed'

        return 'pending'
    }

    standardBuildWorkflowSteps(): Array<{ key: string; label: string; state: string }> {
        return [
            {
                key: 'prepare',
                label: this.$t('Machine.McuUpdateManagerPanel.StepBuildPrepare').toString(),
                state: 'running',
            },
            {
                key: 'checkout',
                label: this.$t('Machine.McuUpdateManagerPanel.StepBuildCheckout').toString(),
                state: 'pending',
            },
            {
                key: 'config',
                label: this.$t('Machine.McuUpdateManagerPanel.StepBuildConfig').toString(),
                state: 'pending',
            },
            {
                key: 'compile',
                label: this.$t('Machine.McuUpdateManagerPanel.StepBuildCompile').toString(),
                state: 'pending',
            },
            {
                key: 'artifact',
                label: this.$t('Machine.McuUpdateManagerPanel.StepBuildArtifact').toString(),
                state: 'pending',
            },
        ]
    }

    standardFlashWorkflowSteps(device: McuUpdateManagerDevice): Array<{ key: string; label: string; state: string }> {
        if (this.isUsbCanBridgeProfile(device)) {
            return [
                {
                    key: 'stop_klipper',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashStopKlipper').toString(),
                    state: 'running',
                },
                {
                    key: 'enter_katapult',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashEnterKatapult').toString(),
                    state: 'pending',
                },
                {
                    key: 'wait_usb_katapult',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashWaitUsbKatapult').toString(),
                    state: 'pending',
                },
                {
                    key: 'flash_firmware',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashUsbKatapultFirmware').toString(),
                    state: 'pending',
                },
                {
                    key: 'verify_klipper',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashVerifyCanUuid').toString(),
                    state: 'pending',
                },
                {
                    key: 'start_klipper',
                    label: this.$t('Machine.McuUpdateManagerPanel.StepFlashStartKlipper').toString(),
                    state: 'pending',
                },
            ]
        }

        return [
            {
                key: 'stop_klipper',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashStopKlipper').toString(),
                state: 'running',
            },
            {
                key: 'enter_katapult',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashEnterKatapult').toString(),
                state: 'pending',
            },
            {
                key: 'verify_katapult',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashVerifyKatapult').toString(),
                state: 'pending',
            },
            {
                key: 'flash_firmware',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashFirmware').toString(),
                state: 'pending',
            },
            {
                key: 'verify_klipper',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashVerifyKlipper').toString(),
                state: 'pending',
            },
            {
                key: 'start_klipper',
                label: this.$t('Machine.McuUpdateManagerPanel.StepFlashStartKlipper').toString(),
                state: 'pending',
            },
        ]
    }

    isUsbCanBridgeProfile(device: McuUpdateManagerDevice): boolean {
        return (
            (device.confirmed_profile ?? '').includes('usb_can_bridge') ||
            (device.confirmed_profile ?? '').includes('stm32h723_can')
        )
    }

    standardVerifyWorkflowSteps(): Array<{ key: string; label: string; state: string }> {
        return [
            {
                key: 'query',
                label: this.$t('Machine.McuUpdateManagerPanel.StepVerifyQuery').toString(),
                state: 'running',
            },
            {
                key: 'compare',
                label: this.$t('Machine.McuUpdateManagerPanel.StepVerifyCompare').toString(),
                state: 'pending',
            },
        ]
    }

    cartographerWorkflowSteps(device: McuUpdateManagerDevice): Array<{ key: string; label: string; state: string }> {
        const usb = this.isCartographerUsb(device)
        const can = this.isCartographerCan(device)
        const pendingCan = this.isCartographerPendingCan(device)
        const runningUsb = busyKey(this.busyAction, device.id, 'cartographer_usb_to_can')
        const runningFlash = busyKey(this.busyAction, device.id, 'cartographer_flash')

        return [
            {
                key: 'usb_deployer',
                label: this.$t('Machine.McuUpdateManagerPanel.CartographerStepUsbDeployer').toString(),
                state: can || pendingCan ? 'done' : runningUsb ? 'running' : usb ? 'active' : 'pending',
            },
            {
                key: 'reconnect_can',
                label: this.$t('Machine.McuUpdateManagerPanel.CartographerStepReconnectCan').toString(),
                state:
                    can || (pendingCan && device.canbus_uuid)
                        ? 'done'
                        : pendingCan
                          ? 'active'
                          : usb
                            ? 'pending'
                            : 'active',
            },
            {
                key: 'confirm_can',
                label: this.$t('Machine.McuUpdateManagerPanel.CartographerStepConfirmCan').toString(),
                state:
                    can && device.confirmation_status === 'confirmed'
                        ? 'done'
                        : pendingCan && device.canbus_uuid
                          ? 'done'
                          : can
                            ? 'active'
                            : 'pending',
            },
            {
                key: 'flash_can',
                label: this.$t('Machine.McuUpdateManagerPanel.CartographerStepFlashCan').toString(),
                state:
                    runningFlash || runningUsb
                        ? 'running'
                        : pendingCan && device.canbus_uuid
                          ? 'active'
                          : can && device.confirmation_status === 'confirmed'
                            ? 'active'
                            : 'pending',
            },
        ]
    }

    workflowStepIcon(state: string): string {
        if (state === 'done') return this.mdiCheckCircle
        if (state === 'running') return this.mdiProgressClock

        return this.mdiCheckboxBlankCircleOutline
    }

    workflowStepColor(state: string): string {
        if (state === 'done') return 'green'
        if (state === 'failed') return 'error'
        if (state === 'running' || state === 'active') return 'warning'

        return 'grey'
    }

    cartographerVersionOptions(device: McuUpdateManagerDevice): FirmwareVersionOption[] {
        return (device.vendor_firmware?.available_versions ?? []).flatMap((option) => {
            const version = option.version ?? ''
            const firmware = option.firmware ?? {}
            const variants: Array<'full' | 'lite'> = []
            if (firmware.full) variants.push('full')
            if (firmware.lite) variants.push('lite')

            return variants.map((flavour) => ({
                flavour,
                kind: 'cartographer',
                label:
                    flavour === 'lite'
                        ? this.$t('Machine.McuUpdateManagerPanel.CartographerFirmwareLiteLabel', { version }).toString()
                        : (option.label ?? `Cartographer ${version}`),
                value: this.cartographerFirmwareKey(version, flavour),
            }))
        })
    }

    cartographerFirmwareKey(version: string, flavour: 'full' | 'lite' = 'full'): string {
        return `${version}:${flavour}`
    }

    parseCartographerFirmwareKey(value: string): { version: string; flavour: 'full' | 'lite' } {
        const [version, rawFlavour] = value.split(':')

        return { version, flavour: rawFlavour === 'lite' ? 'lite' : 'full' }
    }

    setCartographerFirmwareKey(device: McuUpdateManagerDevice, value: string) {
        this.$set(this.selectedCartographerFirmwareKeys, device.id, value)
    }

    selectedCartographerVersion(device: McuUpdateManagerDevice): string {
        return this.selectedCartographerFirmware(device).version
    }

    selectedCartographerFlavour(device: McuUpdateManagerDevice): 'full' | 'lite' {
        return this.selectedCartographerFirmware(device).flavour
    }

    selectedCartographerFirmware(device: McuUpdateManagerDevice): { version: string; flavour: 'full' | 'lite' } {
        const selectedKey = this.selectedCartographerFirmwareKeys[device.id]
        if (selectedKey) return this.parseCartographerFirmwareKey(selectedKey)

        const version = device.vendor_firmware?.selected?.version ?? ''
        const flavour = this.cartographerOptionHasFlavour(device, version, 'full') ? 'full' : 'lite'

        return { version, flavour }
    }

    cartographerOptionHasFlavour(device: McuUpdateManagerDevice, version: string, flavour: 'full' | 'lite'): boolean {
        const option = device.vendor_firmware?.available_versions?.find((item) => item.version === version)

        return !!option?.firmware?.[flavour]
    }

    canFlashDevice(device: McuUpdateManagerDevice): boolean {
        if (this.isCartographer(device)) {
            if (this.isCartographerUsb(device)) return false

            return !!device.actions?.vendor_flash_ready && !!this.selectedCartographerVersion(device)
        }

        return !!device.actions?.can_flash
    }

    async flashDevice(device: McuUpdateManagerDevice) {
        if (this.isCartographer(device)) {
            await this.runRequest('cartographer_flash', device, {
                firmware_version: this.selectedCartographerVersion(device),
                flavour: this.selectedCartographerFlavour(device),
            })
            return
        }

        if (!(await this.confirmAction(this.flashConfirmationText(device)))) return
        await this.runDeviceAction('flash', device)
    }

    async updateCartographerUsbFirmware(device: McuUpdateManagerDevice) {
        const confirmed = await this.confirmAction(
            this.$t('Machine.McuUpdateManagerPanel.CartographerUsbUpdateQuestion', {
                version: this.selectedCartographerVersion(device),
            }).toString()
        )
        if (!confirmed) return

        await this.runRequest('cartographer_flash', device, {
            firmware_version: this.selectedCartographerVersion(device),
            flavour: this.selectedCartographerFlavour(device),
        })
    }

    async switchCartographerUsbToCan(device: McuUpdateManagerDevice) {
        const confirmed = await this.confirmAction(
            this.$t('Machine.McuUpdateManagerPanel.CartographerUsbToCanQuestion').toString()
        )
        if (!confirmed) return

        await this.runRequest('cartographer_usb_to_can', device, {
            phase: 'deploy_katapult',
            device_serial: device.serial,
        })
    }

    async flashCartographerUsbToCanFirmware(device: McuUpdateManagerDevice) {
        if (!device.workflow?.conversion_id || !device.canbus_uuid) return
        const confirmed = await this.confirmAction(
            'Confirm this is the probe you physically reconnected. A new CAN UUID alone cannot identify a Cartographer.\n\n' + this.$t('Machine.McuUpdateManagerPanel.CartographerFlashCanAfterReconnectQuestion', {
                uuid: device.canbus_uuid,
                version: this.selectedCartographerVersion(device),
            }).toString()
        )
        if (!confirmed) return

        await this.runRequest('cartographer_usb_to_can', device, {
            phase: 'flash_can',
            conversion_id: device.workflow.conversion_id,
            canbus_uuid: device.canbus_uuid,
            firmware_version: this.selectedCartographerVersion(device),
            flavour: this.selectedCartographerFlavour(device),
        })
    }

    cartographerDfuVersion(device: McuUpdateManagerDevice, targetProtocol: 'USB' | 'CAN'): string {
        return device.vendor_firmware?.dfu_available_versions?.[targetProtocol]?.[0]?.version ?? ''
    }

    cartographerCanToUsbVersion(device: McuUpdateManagerDevice): string {
        const available = device.vendor_firmware?.can_to_usb?.available_versions ?? []
        const selected = this.selectedCartographerVersion(device)
        const exact = available.find((option) => option.version === selected)

        return exact?.version ?? available[0]?.version ?? ''
    }

    async flashCartographerCanToUsb(device: McuUpdateManagerDevice) {
        const version = this.cartographerCanToUsbVersion(device)
        const confirmed = await this.confirmAction(
            this.$t('Machine.McuUpdateManagerPanel.CartographerCanToUsbQuestion', {
                version,
                uuid: device.canbus_uuid,
            }).toString()
        )
        if (!confirmed) return

        await this.runRequest('cartographer_flash', device, {
            firmware_version: version,
            flavour: 'full',
            target_protocol: 'USB',
        })
    }

    async flashCartographerDfu(device: McuUpdateManagerDevice, targetProtocol: 'USB' | 'CAN') {
        const version = this.cartographerDfuVersion(device, targetProtocol)
        if (!version || !['v3', 'v4'].includes(device.vendor_firmware?.probe_version || '')) {
            this.errorMessage = 'Select the exact Cartographer revision and firmware before flashing.'
            return
        }
        const confirmed = await this.confirmAction(
            this.$t('Machine.McuUpdateManagerPanel.CartographerDfuQuestion', {
                target: targetProtocol,
                version,
            }).toString()
        )
        if (!confirmed) return

        await this.runRequest('cartographer_dfu_flash', device, {
            firmware_version: version,
            target_protocol: targetProtocol,
            probe_version: device.vendor_firmware?.probe_version,
            flavour: 'full',
        })
    }

    refresh(checkUpdates = false): Promise<void> {
        if (this.refreshPromise) return this.refreshPromise

        this.refreshPromise = this.performRefresh(checkUpdates)
        return this.refreshPromise
    }

    async performRefresh(checkUpdates = false) {
        this.loading = true
        this.startScanProgress()

        try {
            const path = '/machine/mcu-update-manager/status' + (checkUpdates ? '?refresh_repositories=true' : '?configured_only=true')
            const status = await this.fetchApi<McuUpdateManagerStatus>(path)
            this.status = status
            await this.refreshAldisStatus()
            this.errorMessage = ''
            this.selectedFirmwareRef = status.firmware_source?.ref ?? this.selectedFirmwareRef
            this.syncSelectedCartographerVersions()
            // A refresh triggered by a completed operation must not await its own poll.
            if (!this.operationRefreshPromise) await this.restoreCachedOperation()
        } catch (error) {
            this.errorMessage = this.formatError(error)
        } finally {
            this.loading = false
            this.loaded = true
            this.refreshPromise = null
            this.stopScanProgress()
        }
    }

    async refreshAldisStatus() {
        try {
            const extensions = await this.mcuListAgents()
            if (!extensions.agents.some((agent) => agent.name === 'aldis')) {
                this.aldisMessage = 'Aldis agent is not connected.'
                this.aldisBlocker = this.aldisMessage
                if (this.aldisRunning) this.aldisTimer = window.setTimeout(() => this.refreshAldisStatus(), 5000)
                return
            }
            const result = await this.mcuAgentRequest({
                agent: 'aldis', method: 'status', arguments: null,
            }) as { api_version?: number; host?: { software_version?: string }; mcus?: Array<{ name: string; state: string; message?: string; actions?: string[] }>; blocker?: { message?: string } | null; run?: { state?: string; messages?: Array<{ message?: string; mcu?: string | null }>; result?: { outcome?: string } | null } | null }
            if (result.api_version !== 1 || !Array.isArray(result.mcus)) {
                this.aldisMessage = 'Aldis returned an unsupported API version or invalid status.'
                this.aldisBlocker = this.aldisMessage
                return
            }
            const reportedMcus = result.mcus.filter((mcu) => mcu && typeof mcu.name === 'string' && typeof mcu.state === 'string')
            if (reportedMcus.length || result.run?.state !== 'running') this.aldisMcus = reportedMcus
            this.aldisHostVersion = result.host?.software_version || ''
            this.aldisBlocker = result.blocker?.message || ''
            this.aldisRunning = result.run?.state === 'running'
            this.aldisRunMessages = (result.run?.messages || []).map((item) => `${item.mcu ? `${item.mcu}: ` : ''}${item.message || ''}`)
            if (this.aldisRunning && this.operationDialogKind !== 'aldis') this.openOperationDialog('Aldis', 'aldis')
            if (this.operationDialogKind === 'aldis' && result.run) {
                this.operationDialogRunning = this.aldisRunning
                this.operationDialogPhase = this.aldisRunning ? 'Updating' : 'Finished'
                if (result.run.result?.outcome === 'failed') this.operationDialogError = 'Aldis reported a failed update. See the log.'
            }
            this.aldisMessage = this.aldisBlocker
            if (this.aldisTimer !== null) window.clearTimeout(this.aldisTimer)
            this.aldisTimer = this.aldisRunning ? window.setTimeout(() => this.refreshAldisStatus(), 2000) : null
        } catch (error) {
            this.aldisMessage = `Aldis status unavailable: ${this.formatError(error)}`
            this.aldisBlocker = this.aldisMessage
            if (this.aldisRunning) this.aldisTimer = window.setTimeout(() => this.refreshAldisStatus(), 5000)
        }
    }

    aldisDevice(device: McuUpdateManagerDevice) {
        const normalize = (value: string) => value.trim().toLowerCase().replace(/^mcu\s+/, '')
        const name = normalize(String(device.name || device.id))
        return this.aldisMcus.find((mcu) => normalize(mcu.name) === name)
    }

    aldisCanUpdate(device: McuUpdateManagerDevice): boolean {
        const mcu = this.aldisDevice(device)
        return !this.isCartographer(device) && !device.actions?.vendor_managed && (!this.advancedMode || this.selectedFirmwareRef === 'current') && !this.aldisBlocker && mcu?.state === 'update_available' && Array.isArray(mcu.actions) && mcu.actions.includes('update')
    }

    aldisFirmwareNewer(device: McuUpdateManagerDevice): boolean {
        const mcu = this.aldisDevice(device)
        return !this.isCartographer(device) && !device.actions?.vendor_managed && mcu?.state === 'current' &&
            typeof mcu.message === 'string' && mcu.message.includes('newer than')
    }

    aldisCanDowngrade(device: McuUpdateManagerDevice): boolean {
        return this.aldisFirmwareNewer(device) && !!this.aldisHostVersion && !this.aldisBlocker &&
            (!this.advancedMode || this.selectedFirmwareRef === 'current')
    }

    async downgradeWithAldis(device: McuUpdateManagerDevice) {
        if (this.busy || this.aldisRunning || this.printerIsPrinting || !this.aldisCanDowngrade(device)) return
        const mcu = this.aldisDevice(device)
        if (!mcu) return
        this.singleUpdateKind = 'downgrade'
        this.singleUpdateDeviceId = device.id
        this.singleUpdateDeviceName = mcu.name
        this.singleUpdateProfileId = ''
        this.singleUpdateProfileName = ''
        this.singleUpdateSettings = []
        this.singleUpdateTarget = this.aldisHostVersion
        this.singleUpdateConfirmed = false
        this.singleUpdateDialog = true
    }

    canUpdateLegacy(device: McuUpdateManagerDevice): boolean {
        return this.aldisDevice(device)?.state === 'unsupported_legacy' && device.confirmed_by_user === true &&
            !!device.actions?.can_build && !!device.actions?.can_flash && !device.actions?.vendor_managed
    }

    async updateLegacy(device: McuUpdateManagerDevice) {
        if (this.busy || this.aldisRunning || this.printerIsPrinting || !this.canUpdateLegacy(device)) return
        const profile = this.status?.profile_catalog?.find((item) => item.id === device.confirmed_profile)
        if (!profile) return
        this.singleUpdatePlanToken = ''
        this.singleUpdateSourceCommit = ''
        const target = this.aldisHostVersion || 'current host version'
        this.busy = true
        this.errorMessage = ''
        try {
            // Obtain the immutable server plan before the user's single review.
            const plan = await this.fetchApi<{ status?: string; confirmation_token?: string; source_commit?: string }>(
                '/machine/mcu-update-manager/update_legacy', {
                    method: 'POST', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ device_id: device.id, firmware_ref: 'current' }),
                }, true)
            if (plan.status !== 'confirmation_required' || !plan.confirmation_token || !/^[a-f0-9]{40}$/i.test(plan.source_commit || ''))
                throw new Error('A matching backend flash plan is required. Update the backend and review again.')
            const current = this.devices.find((item) => item.id === device.id)
            const currentProfile = current && this.selectedCatalogProfile(current)
            if (!current || !this.canUpdateLegacy(current) || current.confirmed_profile !== profile.id ||
                (this.aldisHostVersion || 'current host version') !== target ||
                JSON.stringify(currentProfile?.settings) !== JSON.stringify(profile.settings))
                throw new Error('Device or update settings changed. Review the update again.')
            this.singleUpdateKind = 'legacy'
            this.singleUpdateDeviceId = device.id
            this.singleUpdateDeviceName = device.name || device.id
            this.singleUpdateProfileId = device.confirmed_profile || ''
            this.singleUpdateProfileName = profile.name || this.singleUpdateProfileId
            this.singleUpdateSettings = this.profileSettingsRows(profile.settings?.klipper)
            this.singleUpdateTarget = target
            this.singleUpdatePlanToken = plan.confirmation_token
            this.singleUpdateSourceCommit = plan.source_commit || ''
            this.singleUpdateConfirmed = false
            this.singleUpdateDialog = true
        } catch (error) {
            this.errorMessage = this.formatError(error)
        } finally { this.busy = false }
    }

    basicHardwareName(device: McuUpdateManagerDevice): string {
        return this.selectedCatalogProfile(device)?.name || this.deviceProfileName(device) || device.detected_chip || 'Unknown hardware'
    }

    basicVersionText(device: McuUpdateManagerDevice): string {
        const current = device.firmware_version || 'Unknown version'
        const mcu = this.aldisDevice(device)
        if ((mcu?.state === 'update_available' || this.canUpdateLegacy(device)) && this.aldisHostVersion && current !== this.aldisHostVersion) return `${current} → ${this.aldisHostVersion}`
        if (this.aldisFirmwareNewer(device) && this.aldisHostVersion) return `${current} → ${this.aldisHostVersion}`
        return current
    }

    get aldisUpdateCandidates(): McuUpdateManagerDevice[] {
        return this.devices.filter((device) => this.aldisCanUpdate(device))
    }

    openUpdateAllDialog() {
        if (this.busy || this.aldisRunning || this.printerIsPrinting || !this.aldisUpdateCandidates.length) return
        this.pendingUpdateNames = [...new Set(this.aldisUpdateCandidates.map((device) => this.aldisDevice(device)?.name).filter((name): name is string => !!name))]
        this.updateAllConfirmed = false
        this.updateAllDialog = this.pendingUpdateNames.length > 0
    }

    async updateAllWithAldis() {
        if (!this.updateAllDialog || !this.updateAllConfirmed || this.busy || this.aldisRunning || this.printerIsPrinting) return
        const allowed = new Set(this.aldisUpdateCandidates.map((device) => this.aldisDevice(device)?.name))
        const names = this.pendingUpdateNames.slice()
        if (!names.length || names.some((name) => !allowed.has(name))) {
            this.updateAllDialog = false
            this.aldisMessage = 'Device eligibility changed. Check devices again before updating.'
            return
        }
        this.updateAllDialog = false
        this.aldisRunning = true
        this.aldisRunMessages = []
        this.openOperationDialog(names.join(', '), 'aldis')
        try {
            await this.mcuAgentRequest({
                agent: 'aldis', method: 'update', arguments: { mcus: names },
            })
            await this.refreshAldisStatus()
        } catch (error) {
            this.aldisRunning = false
            this.aldisMessage = `Aldis update failed: ${this.formatError(error)}`
            this.operationDialogRunning = false
            this.operationDialogError = this.aldisMessage
        }
    }

    async updateWithAldis(device: McuUpdateManagerDevice) {
        if (this.busy || this.aldisRunning || this.printerIsPrinting || !this.aldisCanUpdate(device)) return
        const mcu = this.aldisDevice(device)
        if (!mcu) return
        this.singleUpdateKind = 'aldis'
        this.singleUpdateDeviceId = device.id
        this.singleUpdateDeviceName = mcu.name
        this.singleUpdateProfileId = ''
        this.singleUpdateProfileName = ''
        this.singleUpdateSettings = []
        this.singleUpdateTarget = this.aldisHostVersion || 'current host version'
        this.singleUpdateConfirmed = false
        this.singleUpdateDialog = true
    }

    async confirmSingleUpdate() {
        if (!this.singleUpdateDialog || !this.singleUpdateConfirmed || this.busy || this.aldisRunning || this.printerIsPrinting) return
        if (this.singleUpdateKind === 'downgrade') {
            this.busy = true
            try { await this.refreshAldisStatus() } finally { this.busy = false }
            if (!this.singleUpdateDialog || !this.singleUpdateConfirmed || this.aldisRunning || this.printerIsPrinting) return
        }
        const device = this.devices.find((item) => item.id === this.singleUpdateDeviceId)
        if (!device || (this.singleUpdateKind === 'legacy' && (!this.canUpdateLegacy(device) || device.confirmed_profile !== this.singleUpdateProfileId)) ||
            (this.singleUpdateKind === 'aldis' && !this.aldisCanUpdate(device)) ||
            (this.singleUpdateKind === 'downgrade' && !this.aldisCanDowngrade(device)) ||
            (this.aldisHostVersion || 'current host version') !== this.singleUpdateTarget) {
            this.singleUpdateDialog = false
            this.errorMessage = 'Device or update settings changed. Check devices again before updating.'
            return
        }
        if (this.singleUpdateKind === 'legacy') {
            const profile = this.status?.profile_catalog?.find((item) => item.id === this.singleUpdateProfileId)
            if (!this.singleUpdatePlanToken || !profile || JSON.stringify(this.profileSettingsRows(profile.settings?.klipper)) !== JSON.stringify(this.singleUpdateSettings)) {
                this.singleUpdateDialog = false
                this.errorMessage = 'Profile settings changed. Review the update again.'
                return
            }
            this.singleUpdateDialog = false
            const token = this.singleUpdatePlanToken
            this.singleUpdatePlanToken = ''
            await this.runRequest('update_legacy', device, { firmware_ref: 'current', confirmation_token: token })
            return
        }
        const mcu = this.aldisDevice(device)
        if (!mcu || mcu.name !== this.singleUpdateDeviceName) return
        this.singleUpdateDialog = false
        this.aldisRunning = true
        this.aldisRunMessages = []
        this.openOperationDialog(mcu.name, 'aldis')
        try {
            await this.mcuAgentRequest({
                agent: 'aldis', method: 'update', arguments: this.singleUpdateKind === 'downgrade' ? { mcus: [mcu.name], allow_downgrade: true } : { mcus: [mcu.name] },
            })
            await this.refreshAldisStatus()
        } catch (error) {
            this.aldisRunning = false
            this.aldisMessage = `Aldis update failed: ${this.formatError(error)}`
            this.operationDialogRunning = false
            this.operationDialogError = this.aldisMessage
        }
    }

    startScanProgress() {
        this.stopScanProgress()
        this.scanPhaseIndex = 0
        this.scanPhaseTimer = window.setInterval(() => {
            if (this.scanPhaseIndex < 4) this.scanPhaseIndex += 1
        }, 650)
    }

    stopScanProgress() {
        if (this.scanPhaseTimer !== null) window.clearInterval(this.scanPhaseTimer)
        this.scanPhaseTimer = null
    }

    async confirmDevice(device: McuUpdateManagerDevice) {
        const profileId = this.selectedHardwareProfile(device)
        if (!profileId) return

        await this.runRequest('confirm', device, { profile_id: profileId })
    }

    async switchFirmwareRef() {
        const targetRef = this.selectedFirmwareRef
        const option = this.versionOptions.find((item) => item.value === targetRef)
        const label = option?.label ?? targetRef
        let comparisonText: string
        let expectedCurrent: string
        let expectedSelected: string
        try {
            const preview = await this.fetchApi<{ status?: string; message?: string; comparison?: { current: string; selected: string; removed: { count: number; commits: string[] }; added: { count: number; commits: string[] } } }>(
                '/machine/mcu-update-manager/compare_firmware_ref',
                { body: JSON.stringify({ firmware_ref: targetRef }), headers: { 'Content-Type': 'application/json' }, method: 'POST' }
            )
            if (!preview.comparison) throw new Error(preview.message || 'Could not compare the selected versions.')
            expectedCurrent = preview.comparison.current
            expectedSelected = preview.comparison.selected
            const describeChanges = (title: string, changes: { count: number; commits: string[] }) =>
                `${title} (${changes.count}):\n${changes.commits.join('\n') || 'None'}${changes.count > changes.commits.length ? '\n… additional commits not shown' : ''}`
            comparisonText = `${describeChanges('Changes removed', preview.comparison.removed)}\n\n${describeChanges('Changes added', preview.comparison.added)}`
        } catch (error) {
            this.errorMessage = this.formatError(error)
            return
        }
        const confirmed = await this.confirmAction(
            `Switch the Klipper/Kalico host to ${label}?\n\n${comparisonText}\n\nKlipper will stop and restart. This changes the host source and may require configuration changes or matching MCU firmware. Printing will remain unavailable until the printer is ready. Local untracked files are preserved; conflicting changes block the switch.\n\nA commit or tag is intentionally checked out as a detached HEAD. Returning to the local main branch does not automatically update it to the latest remote version.`
        )
        if (!confirmed) return

        this.openOperationDialog('Klipper / Kalico host', 'host')
        this.busy = true
        this.busyAction = 'firmware:switch'
        this.errorMessage = ''
        let backgroundJobStarted = false

        try {
            const result = await this.fetchApi<{ job_id?: string; status?: string; message?: string }>(
                '/machine/mcu-update-manager/switch_firmware_ref',
                {
                    body: JSON.stringify({
                        firmware_ref: targetRef,
                        expected_current: expectedCurrent,
                        expected_selected: expectedSelected,
                    }),
                    headers: { 'Content-Type': 'application/json' },
                    method: 'POST',
                }
            )
            if (result.status === 'blocked')
                throw new Error(result.message || this.$t('Machine.McuUpdateManagerPanel.RequestFailed').toString())
            if (result.job_id) {
                backgroundJobStarted = true
                this.operationDialogJobId = result.job_id
                this.startProgressRefresh()
                await this.refreshOperation()
                return
            }

            this.mcuToast('success',
                this.$t('Machine.McuUpdateManagerPanel.FirmwareVersionSwitched', { version: escapeToast(label) }).toString()
            )
            await this.refresh()
        } catch (error) {
            this.errorMessage = this.formatError(error)
            this.operationDialogError = this.errorMessage
            this.operationDialogRunning = false
        } finally {
            if (!backgroundJobStarted) {
                this.busy = false
                this.busyAction = ''
            }
        }
    }

    async runDeviceAction(action: 'build' | 'flash' | 'verify', device: McuUpdateManagerDevice) {
        await this.runRequest(action, device, { firmware_ref: this.selectedFirmwareRef })
    }

    async runRequest(
        action:
            | 'confirm'
            | 'build'
            | 'flash'
            | 'update_legacy'
            | 'verify'
            | 'cartographer_flash'
            | 'cartographer_usb_to_can'
            | 'cartographer_dfu_flash'
            | 'dfu_flash',
        device: McuUpdateManagerDevice,
        extra: Record<string, unknown> = {}
    ) {
        let backgroundJobStarted = false
        const showDialog = ['build', 'flash', 'update_legacy', 'dfu_flash', 'cartographer_flash', 'cartographer_dfu_flash', 'cartographer_usb_to_can'].includes(action)
        if (showDialog) this.openOperationDialog(device.name || device.id, 'manager')
        this.busy = true
        this.busyAction = `${device.id}:${action}`
        this.errorMessage = ''

        try {
            const result = await this.fetchApi<{
                build?: { build_log?: string; error?: string; status?: string }
                flash?: { error?: string; flash_log?: string; status?: string }
                job_id?: string
                status?: string
            }>(`/machine/mcu-update-manager/${action}`, {
                body: JSON.stringify({
                    device_id: device.id,
                    ...extra,
                }),
                headers: { 'Content-Type': 'application/json' },
                method: 'POST',
            })
            if (result.status === 'cancelled') {
                this.operationDialogRunning = false
                this.operationDialog = false
                return
            }
            if (result.job_id) {
                backgroundJobStarted = true
                if (action === 'dfu_flash' && extra.firmware_kind === 'katapult' && this.wizardProfileId === extra.profile_id) this.wizardKatapultJobId = result.job_id
                if (showDialog) this.operationDialogJobId = result.job_id
                this.startProgressRefresh()
                this.mcuToast('info',
                    this.$t('Machine.McuUpdateManagerPanel.ActionStarted', {
                        action: this.$t(`Machine.McuUpdateManagerPanel.${this.actionKey(action)}`),
                        name: escapeToast(device.name || device.id),
                    }).toString()
                )
                await this.refreshOperation()
                return
            }

            const operation = result.flash ?? result.build
            const operationStatus = operation?.status ?? result.status
            if (operationStatus === 'failed') {
                const logPath = result.flash?.flash_log ?? result.build?.build_log
                const log = logPath ? ` ${this.$t('Machine.McuUpdateManagerPanel.LogFile').toString()}: ${logPath}` : ''
                await this.refresh()
                throw new Error(
                    `${operation?.error ?? this.$t('Machine.McuUpdateManagerPanel.RequestFailed').toString()}.${log}`
                )
            }
            if (action === 'cartographer_usb_to_can' && result.status === 'awaiting_can_reconnect') {
                this.mcuToast('info', this.$t('Machine.McuUpdateManagerPanel.CartographerReconnectCan').toString())
            } else {
                this.mcuToast('success',
                    this.$t('Machine.McuUpdateManagerPanel.ActionStarted', {
                        action: this.$t(`Machine.McuUpdateManagerPanel.${this.actionKey(action)}`),
                        name: escapeToast(device.name || device.id),
                    }).toString()
                )
            }
            await this.refresh()
        } catch (error) {
            const message = this.formatError(error)
            await this.refresh()
            this.errorMessage = message
            if (showDialog) this.operationDialogError = message
        } finally {
            if (!backgroundJobStarted) {
                if (showDialog) this.operationDialogRunning = false
                this.busy = false
                this.busyAction = ''
                this.stopProgressRefresh()
            }
        }
    }

    startProgressRefresh() {
        this.stopProgressRefresh()
        this.progressRefreshTimer = window.setInterval(() => {
            this.refreshOperation()
        }, 2000)
    }

    async restoreCachedOperation() {
        await this.refreshOperation()
        if (this.busy) this.startProgressRefresh()
    }

    refreshOperation(): Promise<void> {
        if (this.operationRefreshPromise) return this.operationRefreshPromise
        this.operationRefreshPromise = this.performOperationRefresh()
        return this.operationRefreshPromise
    }

    async performOperationRefresh() {
        try {
            const snapshot = await this.fetchApi<McuUpdateManagerOperationStatus>(
                '/machine/mcu-update-manager/operation'
            )
            const job = snapshot.job
            this.operationRecoveryRequired = job?.status === 'interrupted'
            this.recoveryJobId = this.operationRecoveryRequired ? (job?.job_id || '') : ''
            const active = ['queued', 'running'].includes(job?.status ?? '')
            if (job?.job_id && job.job_id === this.wizardKatapultJobId && job.action === 'dfu_flash' && job.status === 'ok' && !this.wizardKatapultFlashed) {
                this.wizardKatapultFlashed = true
                this.continueWizardAfterKatapult()
            }

            if (job && ['switch_firmware_ref', 'legacy_update', 'build', 'flash', 'dfu_flash', 'cartographer_flash', 'cartographer_dfu_flash', 'cartographer_usb_to_can'].includes(job.action || '') && (active || this.operationDialogJobId === job.job_id)) {
                if (active && this.operationDialogJobId !== job.job_id) {
                    this.openOperationDialog(job.device_id || 'Klipper / Kalico host', 'manager')
                    this.operationDialogJobId = job.job_id || ''
                }
                this.operationDialogRunning = active
                this.operationDialogPhase = job.phase || job.status || 'Preparing'
                this.operationDialogError = job.error || ''
                if (job.action === 'switch_firmware_ref' && !active && isRecord(job.result)) {
                    const host = job.result.host
                    if (isRecord(host)) {
                        this.operationDialogBuildLog = `Host version: ${host.version || 'unknown'}\nPrinter state: ${host.state || 'unknown'}\n${host.message || ''}`
                        if (host.state !== 'ready') this.operationDialogWarning = 'Host version was verified, but the printer is not ready. Check the printer state before continuing.'
                    }
                }
                const op = snapshot.operation
                const isCurrent = !!op?.started_at && !!job.started_at && Date.parse(op.started_at) >= Date.parse(job.started_at)
                if (isCurrent && op?.log_tail) {
                    if (op.action === 'build_firmware') this.operationDialogBuildLog = op.log_tail
                    else this.operationDialogFlashLog = op.log_tail
                }
                if (isCurrent && op?.warning) this.operationDialogWarning = op.warning
            }

            if (job?.device_id && snapshot.operation) {
                const device = this.devices.find((item) => item.id === job.device_id)
                if (device) this.$set(device, 'last_operation', snapshot.operation)
            }

            if (active && job) {
                this.busy = true
                this.busyAction = this.cachedBusyAction(job)
                const phases: Record<string, string> = { checking: 'Checking device', building: 'Compiling firmware', flashing: 'Flashing and verifying' }
                this.legacyUpdatePhase = job.action === 'legacy_update' ? (phases[job.phase || ''] || 'Preparing update') : ''
                return
            }

            if (this.busy && job?.completed_at) {
                this.busy = false
                this.busyAction = ''
                this.stopProgressRefresh()
                if (job.action === 'switch_firmware_ref') {
                    await this.mcuRefreshSoftwareVersions()
                }
                if (!this.refreshPromise) await this.refresh()
                if (job.status === 'failed' || job.status === 'interrupted' || job.status === 'blocked') {
                    this.errorMessage = job.error || this.$t('Machine.McuUpdateManagerPanel.RequestFailed').toString()
                } else if (isRecord(job.result) && typeof job.result.detected_serial === 'string') {
                    this.mcuToast('success',
                        this.$t('Machine.McuUpdateManagerPanel.UsbSerialDetected', {
                            serial: escapeToast(job.result.detected_serial),
                        }).toString()
                    )
                }
            }
        } catch (error) {
            // Older backends may not expose saved operations. Never hide a lost active job.
            if (!this.busy && error instanceof McuUpdateManagerApiError && error.status === 404) return
            this.errorMessage = this.formatError(error)
        } finally {
            this.operationRefreshPromise = null
        }
    }

    stopProgressRefresh() {
        if (this.progressRefreshTimer === null) return
        window.clearInterval(this.progressRefreshTimer)
        this.progressRefreshTimer = null
    }

    cachedBusyAction(job: McuUpdateManagerCachedJob): string {
        if (job.action === 'switch_firmware_ref') return 'firmware:switch'
        return job.device_id ? `${job.device_id}:${job.action ?? ''}` : `firmware:${job.action ?? ''}`
    }

    actionKey(action: string) {
        if (action === 'build') return 'Build'
        if (action === 'flash' || action === 'cartographer_flash' || action === 'update_legacy') return 'Flash'
        if (action === 'cartographer_usb_to_can') return 'CartographerUsbToCan'
        if (action === 'cartographer_dfu_flash') return 'CartographerDfuFlash'
        if (action === 'dfu_flash') return 'DfuFlash'
        if (action === 'confirm') return 'ConfirmProfile'

        return 'Verify'
    }

    async fetchApi<T>(path: string, init?: RequestInit, previewOnly = false): Promise<T> {
        if (init?.method?.toUpperCase() === 'POST') {
            const protocol = await this.fetchApi<{ api_version?: number }>('/machine/mcu-update-manager/protocol')
            if (protocol.api_version !== 2) throw new Error('Install matching mcu-update-manager UI and backend before making changes.')
            const body: unknown = JSON.parse(String(init.body || '{}'))
            if (!isRecord(body)) throw new Error('Invalid MCU request body.')
            init = { ...init, body: JSON.stringify({ ...body, protocol_version: 2 }) }
        }
        const response = await this.mcuFetch(path, init)
        const text = await response.text()
        let payload: unknown
        try {
            payload = text ? JSON.parse(text) : null
        } catch (error) {
            if (!response.ok) throw new McuUpdateManagerApiError(text || response.statusText, response.status)
            throw error
        }
        if (!response.ok) {
            const errorPayload = isRecord(payload) && isRecord(payload.error) ? payload.error : null
            const message = errorPayload?.message ?? (isRecord(payload) ? payload.message : null) ?? response.statusText
            const detail = !message || message === 'Unknown' ? JSON.stringify(payload) : message
            throw new McuUpdateManagerApiError(String(detail), response.status)
        }

        const result = isRecord(payload) && 'result' in payload ? payload.result : payload
        if (init?.method?.toUpperCase() === 'POST' && isRecord(result) && result.status === 'confirmation_required') {
            if (typeof result.confirmation_token !== 'string' || typeof result.summary !== 'string') {
                throw new Error('Backend returned an invalid flash confirmation plan.')
            }
            const body: unknown = JSON.parse(String(init.body || '{}'))
            if (!isRecord(body)) throw new Error('Invalid MCU request body.')
            if (body.confirmation_token) throw new Error('Backend did not accept the confirmed flash plan.')
            if (previewOnly) return result as T
            if (!await this.confirmAction(result.summary)) return { status: 'cancelled' } as T
            return await this.fetchApi<T>(path, { ...init, body: JSON.stringify({ ...body, confirmation_token: result.confirmation_token }) })
        }
        return result as T
    }

    formatError(error: unknown): string {
        if (typeof error === 'object' && error && 'message' in error) return String(error.message)
        if (typeof error === 'string') return error

        return this.$t('Machine.McuUpdateManagerPanel.RequestFailed').toString()
    }

    syncSelectedCartographerVersions() {
        for (const device of this.devices) {
            if (!this.isCartographer(device)) continue
            if (this.selectedCartographerFirmwareKeys[device.id]) continue

            const version =
                device.vendor_firmware?.selected?.version ?? device.vendor_firmware?.available_versions?.[0]?.version
            if (version) {
                const flavour = this.cartographerOptionHasFlavour(device, version, 'full') ? 'full' : 'lite'
                this.$set(
                    this.selectedCartographerFirmwareKeys,
                    device.id,
                    this.cartographerFirmwareKey(version, flavour)
                )
            }
        }
    }
}

function busyKey(value: string, deviceId: string, action: string): boolean {
    return value === `${deviceId}:${action}`
}

function escapeToast(value: string): string {
    const entities: Record<string, string> = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
    return value.replace(/[&<>"']/g, (character) => entities[character])
}
</script>

<style scoped>
.mcu-update-manager-profile-settings {
    max-width: 620px;
    overflow-wrap: anywhere;
}

.mcu-update-manager-profile-setting {
    display: grid;
    grid-template-columns: minmax(110px, 170px) minmax(0, 1fr);
    gap: 8px;
    padding: 2px 0;
}

.mcu-update-manager-device-id {
    overflow-wrap: anywhere;
}

.mcu-update-manager-version-select {
    max-width: 420px;
}

.mcu-update-manager-workflow {
    max-width: 620px;
}

.mcu-update-manager-workflow-step {
    min-height: 24px;
}

.mcu-update-manager-workflow-step.is-pending {
    opacity: 0.65;
}

.mcu-update-manager-log-tail {
    max-height: 220px;
    overflow: auto;
    white-space: pre-wrap;
    word-break: break-word;
}

.mcu-update-manager-config-snippet {
    max-width: 620px;
    padding: 8px 10px;
    overflow: auto;
    background: rgba(127, 127, 127, 0.12);
    border-left: 3px solid var(--v-info-base);
    white-space: pre-wrap;
    word-break: break-word;
}
</style>
