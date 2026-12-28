// SPDX-License-Identifier: BSD-2-Clause-Patent
#include "Tb371fcStorageBringup.h"
#include <libkern/libkern.h>

namespace {
// Constant/BSS initialization only. Not a constructor or matching provider.
tb371fc_storage::State storage_state;
void storage_log(tb371fc_storage::Event event, const tb371fc_storage::Report &r) {
  printf("[TB371FC storage] seq=%u event=%u stage=%s err=%u backend=%u next=%s\n",
    r.sequence, static_cast<unsigned>(event), tb371fc_storage::stageName(r.stage),
    static_cast<unsigned>(r.error), r.backend_result, tb371fc_storage::gateName(r.gate));
  if (event == tb371fc_storage::Event::ObserveReturn)
    printf("[TB371FC storage] diag=%u completed=%u reads=%u map=%u unmap=%u fail=0x%llx\n",
      static_cast<unsigned>(r.diagnostic.error), static_cast<unsigned>(r.diagnostic.completed_stage),
      r.diagnostic.attempted_reads, r.diagnostic.mapped_pages, r.diagnostic.released_pages,
      static_cast<unsigned long long>(r.diagnostic.failed_mapping));
  if (event == tb371fc_storage::Event::ActivateReturn || event == tb371fc_storage::Event::ReadReturn ||
      event == tb371fc_storage::Event::StopReturn)
    printf("[TB371FC storage] rt=%u handoff=%u owner=%u cmd=%u policy=%u blocks=%llu blockbytes=%u compared=%u match=%u\n",
      static_cast<unsigned>(r.runtime.error), static_cast<unsigned>(r.runtime.handoff.error),
      static_cast<unsigned>(r.runtime.owner_error), static_cast<unsigned>(r.runtime.command.error),
      static_cast<unsigned>(r.runtime.command.policy_error),
      static_cast<unsigned long long>(r.capacity.blocks),
      r.capacity.block_bytes, r.compared_bytes, r.reference_matched ? 1U : 0U);
}
const tb371fc_storage::Backend storage_backend = {
  sm8250_ufs_adapter_init, sm8250_ufs_observe, sm8250_ufs_allocate, sm8250_ufs_activate,
  sm8250_ufs_read_known, sm8250_ufs_stop, sm8250_ufs_discard_unused, storage_log,
};
} // namespace
extern "C" void tb371fc_storage_bringup_init(void) {
  (void)tb371fc_storage::initialize(storage_state, storage_backend, nullptr);
}
extern "C" unsigned tb371fc_storage_bringup_status(tb371fc_storage::Report *out) {
  return static_cast<unsigned>(tb371fc_storage::status(storage_state, out));
}
extern "C" unsigned tb371fc_storage_bringup_observe(const sm8250_ufs::DiagnosticRequest *input, tb371fc_storage::Report *out) {
  return static_cast<unsigned>(tb371fc_storage::observe(storage_state, storage_backend, input, out));
}
extern "C" unsigned tb371fc_storage_bringup_allocate(const sm8250_ufs::RuntimeAccess *input, tb371fc_storage::Report *out) {
  return static_cast<unsigned>(tb371fc_storage::allocate(storage_state, storage_backend, input, out));
}
extern "C" unsigned tb371fc_storage_bringup_activate(const sm8250_ufs::RuntimeStart *input, tb371fc_storage::Report *out) {
  return static_cast<unsigned>(tb371fc_storage::activate(storage_state, storage_backend, input, out));
}
extern "C" unsigned tb371fc_storage_bringup_read_known(uint64_t lba, const uint8_t *reference, uint8_t *output,
                                                   size_t bytes, tb371fc_storage::Report *out) {
  return static_cast<unsigned>(tb371fc_storage::readKnown(storage_state, storage_backend, lba, reference, output, bytes, out));
}
extern "C" unsigned tb371fc_storage_bringup_stop(tb371fc_storage::Report *out) {
  return static_cast<unsigned>(tb371fc_storage::stop(storage_state, storage_backend, out));
}
extern "C" unsigned tb371fc_storage_bringup_discard_unused(tb371fc_storage::Report *out) {
  return static_cast<unsigned>(tb371fc_storage::discardUnused(storage_state, storage_backend, out));
}
