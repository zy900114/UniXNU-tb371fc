// SPDX-License-Identifier: BSD-2-Clause-Patent
// Read-only SHNGROOT manifest + 512B window IOBlockStorageDevice + APFS root mount probe.
#include "Tb371fcStoragePower.h"
#include "Tb371fcStorageBringup.h"
#include "r41/bootstrap-domain/Tb371fcStorageDomain.cpp"
#include "r41/R35Record.c"
#include "r41/KnownBlockReference.cpp"
#include "r41/R41UfsTransport.cpp"
#include "r41/R41Entry.cpp"
