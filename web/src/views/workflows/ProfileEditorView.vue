<template>
<section><div data-workflow-body>
                <v-alert v-if="core.customProfileError" dense text type="error">{{ core.customProfileError }}</v-alert>
                <v-alert v-if="core.customHardwareOptionsError" dense text type="error">
                    Hardware choices could not be loaded: {{ core.customHardwareOptionsError }}
                    Update the mcu-update-manager backend and restart Moonraker.
                    <v-btn small text color="error" :loading="core.customHardwareOptionsLoading" @click="core.loadCustomHardwareOptions">Retry</v-btn>
                </v-alert>
                <v-alert dense text type="warning">
                    Verify the exact board revision, pins and bootloader offset before building or flashing.
                    Saving a profile does not flash a device.
                </v-alert>
                <v-autocomplete v-if="!core.editingCustomProfileId" v-model="core.customProfileTemplateId"
                    :items="core.customProfileTemplates" item-text="label" item-value="value"
                    label="Start from an existing profile (optional)" clearable outlined dense
                    :disabled="core.customProfileSaving || core.customHardwareOptionsLoading || !!core.customHardwareOptionsError" @change="core.loadCustomProfileTemplate" />
                <v-row dense>
                    <v-col cols="12" sm="7"><v-text-field v-model="core.customProfileFields.name" label="Profile name" outlined dense /></v-col>
                    <v-col cols="12" sm="5"><v-text-field v-model="core.customProfileFields.vendor" label="Vendor" outlined dense /></v-col>
                    <v-col cols="12"><v-select v-model="core.customProfileFields.family" label="Category" outlined dense
                        :items="['mainboard', 'toolhead', 'expansion', 'mmu', 'cartographer', 'beacon']" /></v-col>
                    <v-col cols="12" class="subtitle-2">Klipper / Kalico</v-col>
                    <v-col cols="12" sm="6"><v-select v-model="core.customProfileFields.architecture" label="Micro-controller architecture" outlined dense
                        :items="['stm32', 'rp2040']" @change="core.customArchitectureChanged" /></v-col>
                    <v-col cols="12" sm="6"><v-select v-model="core.customProfileFields.processor" label="Processor model" outlined dense
                        :items="core.customProcessorOptions" @change="core.customProcessorChanged" /></v-col>
                    <v-col cols="12" sm="6"><v-select v-model="core.customProfileFields.bootloader_offset" label="Bootloader offset" outlined dense
                        :items="core.customBootloaderOffsets" @change="core.customOffsetChanged" /></v-col>
                    <v-col v-if="core.customProfileFields.architecture === 'stm32'" cols="12" sm="6"><v-select v-model="core.customProfileFields.clock_reference" label="Clock reference" outlined dense
                        :items="core.customProcessor?.clock_references ?? []" /></v-col>
                    <v-col cols="12" sm="6"><v-select v-model="core.customCommunicationChoice" label="Communication interface" outlined dense
                        :items="core.customCommunicationChoices" item-text="label" item-value="value" :disabled="!core.customProcessor" /></v-col>
                    <v-col v-if="core.customProfileFields.communication === 'usb_to_canbus_bridge'" cols="12" sm="6">
                        <v-select v-model="core.customCanPins" label="CAN bus interface" outlined dense
                            :items="core.customCanPinChoices" item-text="label" item-value="value" :disabled="!core.customProcessor" /></v-col>
                    <v-col v-if="core.customProfileFields.communication !== 'canbus' && core.customProfileFields.architecture === 'stm32'" cols="12" sm="6">
                        <v-select v-model="core.customProfileFields.usb_pins" label="USB pins" outlined dense :items="['PA11/PA12']" /></v-col>
                    <v-col cols="12" sm="6"><v-select v-model="core.customProfileFields.chip" label="Detected MCU chip" outlined dense
                        :items="core.customProcessor?.chips ?? []" :disabled="!core.customProcessor" /></v-col>
                    <v-col cols="12" sm="6"><v-select v-model="core.customProfileFields.transport" label="Detected transport" outlined dense
                        :items="[core.customProfileFields.communication === 'usb' ? 'usb' : 'can']" disabled /></v-col>
                    <v-col cols="12" sm="6"><v-select v-model="core.customProfileFields.flash_method" label="Update method" outlined dense
                        :items="core.customFlashMethods" /></v-col>
                    <v-col cols="12" sm="6"><v-select v-model="core.customProfileFields.initial_flash_method" label="Initial flash method" outlined dense
                        :items="core.customProfileFields.architecture === 'rp2040' ? ['rp2040_bootsel_make_flash'] : ['dfu_util', 'klipper_make_flash_dfu', 'sdcard']" /></v-col>
                    <v-col v-if="core.customProfileFields.architecture === 'stm32' && core.customProfileFields.initial_flash_method !== 'sdcard'" cols="12" sm="6">
                        <v-select v-model="core.customProfileFields.dfu_vid_pid" label="DFU VID:PID" outlined dense :items="['0483:df11']" /></v-col>
                    <v-col cols="12"><v-checkbox v-model="core.customProfileFields.use_katapult" label="Build Katapult for this board" hide-details @change="core.customKatapultChanged" /></v-col>
                    <template v-if="core.customProfileFields.use_katapult">
                        <v-col cols="12" class="subtitle-2">Katapult</v-col>
                        <v-col cols="12" sm="6"><v-select v-model="core.customProfileFields.application_start_offset"
                            label="Katapult application start offset" outlined dense disabled
                            :items="[core.customProfileFields.bootloader_offset]" /></v-col>
                        <v-col v-if="core.customProfileFields.architecture === 'stm32'" cols="12" sm="6"><v-select v-model="core.customProfileFields.bootloader_clock_reference"
                            label="Katapult clock reference" outlined dense
                            :items="core.customProcessor?.clock_references ?? []" /></v-col>
                        <v-col cols="12" sm="6"><v-select v-model="core.customKatapultCommunicationChoice"
                            label="Katapult communication interface" outlined dense
                            :items="core.customKatapultCommunicationChoices" item-text="label" item-value="value" :disabled="!core.customProcessor" /></v-col>
                        <v-col v-if="core.customProfileFields.bootloader_communication === 'usb' && core.customProfileFields.architecture === 'stm32'" cols="12" sm="6">
                            <v-select v-model="core.customProfileFields.bootloader_usb_pins" label="Katapult USB pins" outlined dense :items="['PA11/PA12']" /></v-col>
                    </template>
                </v-row>
            </div>
<footer data-workflow-actions>
                <v-spacer />
                <v-btn text @click="core.profileEditorOpen = false">Cancel</v-btn>
                <v-btn color="primary" :loading="core.customProfileSaving" :disabled="!core.customProcessor || !!core.customHardwareOptionsError" @click="core.saveCustomProfile">Save profile</v-btn>
            </footer></section>
</template>
<script lang="ts">
import { Component, Prop, Vue } from 'vue-property-decorator'
import FirmwareController from '../../services/FirmwareController'
@Component
export default class ProfileEditorView extends Vue {
  @Prop({ required: true }) readonly core!: InstanceType<typeof FirmwareController>
}
</script>
