// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <stdint.h>
// TB371FC storage glue.
//
// tb371fc_rtc_on_store_ready is the hook R41Entry.cpp calls once the store is
// ready. The j716f port defines it in its RTC driver; this board has no RTC
// source yet, so keep a no-op here until the power/RTC archive replaces it.

extern "C" void tb371fc_rtc_on_store_ready(void)
{
}

// NativeRamBlock.cpp holds a weak_import reference to this UFS store direct
// read. No ShengUfs module is selected in this board build, so provide a
// definition that fails and lets NativeRamBlock fall back to its own read loop.
extern "C" int native_ufs_store_readv(const void *runs, uint32_t count)
{
    (void)runs;
    (void)count;
    return -1;
}
