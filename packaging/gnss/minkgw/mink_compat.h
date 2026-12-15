// SPDX-License-Identifier: BSD-3-Clause-Clear
/* Constants missing from the public minkipc MinkSocket (docs/gps.md).
 * GENERIC/PRIMORDIAL: the object table is MAX_OBJECT_COUNT (1024) long and
 * "the primordial handle is always the maximum" (ObjectTable.c). */
#pragma once
#define GENERIC_HANDLE 0
#define PRIMORDIAL_HANDLE (1024 - 1)
#define Object_OP_unwrapFd (ObjectOp_LOCAL + 1)
#include <stdint.h>
#include "object.h"
/* fdwrapper.c calls this helper; same shape as the other Object_* inlines. */
static inline int32_t Object_unwrapFd(Object o, int *fd)
{
  ObjectArg a[1];
  a[0].b = (ObjectBuf){ fd, sizeof(int) };
  return Object_invoke(o, Object_OP_unwrapFd, a, ObjectCounts_pack(0, 1, 0, 0));
}
