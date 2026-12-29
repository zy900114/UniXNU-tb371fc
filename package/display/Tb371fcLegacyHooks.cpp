// SPDX-License-Identifier: BSD-2-Clause-Patent
// TB371FC legacy-display glue: symbols the XNU hooks and the migrated board
// display code expect, but that are not provided by the original kext ABI.
//
// native_legacy_panel_off / native_external_display_active are called by the
// shared ArmCpu/XNU code. tb371fc_console_handoff is a board glue symbol
// consumed by DisplaySupport.cpp. The native_legacy_surface_* accessors read
// the 21H461 IOSurface fields (48/88/96/104/128/144/152). The three probe
// entry points are the hooks XNU calls (bsd_init.c, IOUserClient.cpp).
// tb371fc_input_start has a real definition in package/input; keep this weak
// so the input archive overrides it once compiled.

#include <IOKit/IOService.h>
#include <IOKit/IOMemoryDescriptor.h>

extern "C" void native_legacy_display_start(void);
extern "C" void native_legacy_display_late_start(void);

extern "C" {

extern "C" volatile uint32_t native_legacy_panel_off = 0;

int native_external_display_active(void)
{
    return 0;
}

int tb371fc_console_handoff(void)
{
    return 0;
}

void native_legacy_display_probe(void)
{
    native_legacy_display_start();
}

void native_legacy_display_late_probe(void)
{
    native_legacy_display_late_start();
}

void native_gpu_probe(void)
{
}

__attribute__((weak)) void tb371fc_input_start(void)
{
}

IOMemoryDescriptor *native_legacy_surface_descriptor(OSObject *surface)
{
    return *reinterpret_cast<IOMemoryDescriptor **>(reinterpret_cast<char *>(surface) + 48);
}

uint64_t native_legacy_surface_width(OSObject *surface)
{
    return *reinterpret_cast<uint64_t *>(reinterpret_cast<char *>(surface) + 88);
}

uint64_t native_legacy_surface_height(OSObject *surface)
{
    return *reinterpret_cast<uint64_t *>(reinterpret_cast<char *>(surface) + 96);
}

uint64_t native_legacy_surface_stride(OSObject *surface)
{
    return *reinterpret_cast<uint64_t *>(reinterpret_cast<char *>(surface) + 104);
}

uint64_t native_legacy_surface_allocation(OSObject *surface)
{
    return *reinterpret_cast<uint64_t *>(reinterpret_cast<char *>(surface) + 144);
}

uint32_t native_legacy_surface_format(OSObject *surface)
{
    return *reinterpret_cast<uint32_t *>(reinterpret_cast<char *>(surface) + 128);
}

uint32_t native_legacy_surface_planes(OSObject *surface)
{
    return *reinterpret_cast<uint32_t *>(reinterpret_cast<char *>(surface) + 152);
}

}
