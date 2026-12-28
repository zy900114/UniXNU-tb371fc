// SPDX-License-Identifier: BSD-2-Clause-Patent
#ifndef TB371FC_R41_ROOT_WINDOW_DEVICE_H
#define TB371FC_R41_ROOT_WINDOW_DEVICE_H

#include <stddef.h>
#include <stdint.h>

class IOService;
namespace tb371fc_r41 {
class Transport;
}

extern "C" {
size_t tb371fc_r41_base_class_size(void);
IOService *tb371fc_r41_create_window_device(tb371fc_r41::Transport *transport,
                                          unsigned window_id,
                                          const char *label,
                                          uint64_t abs_offset_bytes,
                                          uint64_t window_bytes);
void tb371fc_r41_window_stats(unsigned window_id,
                            uint64_t *reads, uint64_t *bytes_read,
                            uint64_t *writes_refused, uint64_t *errors);
}

#endif
