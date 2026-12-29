// SPDX-License-Identifier: BSD-2-Clause-Patent
// TB371FC legacy-display hooks still referenced by the shared ArmCpu/XNU code.
//
// native_legacy_panel_off / native_external_display_active are not provided by
// the migrated GopFramebuffer sources, so the display archive provides them.
// tb371fc_console_handoff is a board glue symbol consumed by DisplaySupport.cpp.
// tb371fc_input_start has a real definition in package/input; keep this weak so
// the input archive overrides it once compiled.

extern "C" {

void native_legacy_panel_off(void)
{
}

int native_external_display_active(void)
{
    return 0;
}

int tb371fc_console_handoff(void)
{
    return 0;
}

__attribute__((weak)) void tb371fc_input_start(void)
{
}

}
