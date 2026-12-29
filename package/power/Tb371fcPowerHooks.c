// SPDX-License-Identifier: BSD-2-Clause-Patent
// TB371FC platform power hooks consumed by drivers/ArmCpu (weak_import).
//
// ArmCpu stores its own handlers into these pointer variables at boot
// (armcpuPlatformSleep / ArmCpu::psciIdleEnter) and only uses them when the
// matching boot arguments (platform-sleep=1 / armcpu-psci-idle) are given.
// arm64_platform_sleep_hook is already provided as a weak variable by
// package/storage (r41/R41Entry.cpp), so it is not repeated here.
//
// sheng_system_sleeping is a live state flag, not a function; the GPU render
// query is a function. Both are declared weak_import by ArmCpu, so they must
// have exactly these object types for the NULL checks and atomic loads.

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// boolean_t (*)(cpu_id_t, boolean_t, boolean_t (*)(void))
int (*arm64_platform_idle_enter_hook)(int cpu_id, int no_local_timer, int (*migrate_local_timers)(void)) = 0;

// void (*)(cpu_id_t)
void (*arm64_platform_idle_resume_hook)(int cpu_id) = 0;

// volatile uint32_t: nonzero while the system is asleep.
volatile uint32_t sheng_system_sleeping = 0;

// bool: whether the scheduler has an active GPU render.
int sheng_sched_has_active_gpu_render(void)
{
    return 0;
}

#ifdef __cplusplus
}
#endif
