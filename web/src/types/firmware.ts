export interface FirmwareVersionOption {
    version?: string
    subject?: string
    available?: boolean
    flavour?: 'full' | 'lite'
    kind: string
    label: string
    ref?: string | null
    value: string
}

export interface McuUpdateManagerArtifact {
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

export interface McuUpdateManagerProfileMatch {
    id: string
    name?: string
    reasons?: string[]
    score?: number
}

export interface McuUpdateManagerArtifactHistory {
    created_at?: string
    exists?: boolean
    kind?: string
    label?: string
    path?: string
    ref?: string
}

export interface McuUpdateManagerOperation {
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

export interface McuUpdateManagerDevice {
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
            confirmed_revision?: string | null
            revision_options?: Array<{ value: string; label: string }>
            expected_accelerometer?: string | null
            documentation_url?: string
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

export interface McuUpdateManagerStatus {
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

export interface CustomProfileFields {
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

export interface CustomProcessorOptions {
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

export interface McuUpdateManagerCachedJob {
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

export interface McuUpdateManagerOperationStatus {
    job?: McuUpdateManagerCachedJob | null
    operation?: McuUpdateManagerOperation | null
    status?: string
}
