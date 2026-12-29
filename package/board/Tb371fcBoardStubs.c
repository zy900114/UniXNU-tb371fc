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

// Platform power hooks now live in package/power/Tb371fcPowerHooks.c
// (pointer variables, matching ArmCpu's weak_import declarations).
// Legacy display hooks live in package/display/Tb371fcLegacyHooks.cpp.
// Storage/VerifiedRoot symbols live in build-tb371fc-storage-active.py.
// Nothing left in this bridging file; kept as the AppleKeyStoreState
// embedded-component provider entry.

// Storage / VerifiedRoot bridging symbols now come from
// build-tb371fc-storage-active.py (libTb371fcStorageBringup.a).

#ifdef __cplusplus
}
#endif
