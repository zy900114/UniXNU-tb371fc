// SPDX-License-Identifier: BSD-2-Clause-Patent
// TB371FC temporary board bridging stubs.
//
// These symbols are referenced by the official ArmCpu / owner-root XNU patches
// and are normally provided by a board-specific display/power/storage archive
// (see Denis0x00/UniXNU-j716f's build-j716f-display-keystore.py and
// build-j716f-storage-active.py). They are provided here as neutral defaults so
// the kernel can link while the TB371FC board archives are developed.
//
// DO NOT treat a kernel linked with these stubs as bootable or flashable.

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// ArmCpu / platform sleep hooks
void arm64_platform_idle_enter_hook(void) {}
void arm64_platform_idle_resume_hook(void) {}
void arm64_platform_sleep_hook(void) {}
int sheng_system_sleeping(void) { return 0; }
int sheng_sched_has_active_gpu_render(void) { return 0; }

// Legacy display panel power hook / external display presence
void native_legacy_panel_off(void) {}
int native_external_display_active(void) { return 0; }

// Owner root / RamBlock / GPU addon bridge
void native_ram_block_gpu_addon(void) {}
void native_ram_block_volume_seed(void) {}
int native_verified_block_root_authorized(void) { return 0; }
void native_verified_block_manifest_sha384(void) {}
void native_verified_block_volume_device(void) {}

#ifdef __cplusplus
}
#endif
