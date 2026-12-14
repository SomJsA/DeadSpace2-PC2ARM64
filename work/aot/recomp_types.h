// Minimal recompilation runtime for the lifted 32-bit x86 functions.
//
// This header supplies exactly what the checked lift emitted by
// reference/x86-recomp-lifter/tools/lift_game.py expects: the guest register
// file, a flat guest address space, and the x86 flag predicates. Registers are
// file-scope globals because the lifted leaf function has no calls, so the
// caller can stage the guest stack and read EAX afterwards.
#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// Guest address 0 maps here. Only the low 1 MiB of the 64 MiB region is used.
extern uint8_t* g_recomp_mem;
extern uint32_t g_recomp_entries;   // lifted function entries
extern uint32_t g_recomp_backedges; // loop backedges taken

extern uint32_t eax, ebx, ecx, edx, esi, edi, ebp, esp;

// Allocates the guest memory on first use. Returns 0 on success.
int ds2_aot_init(void);

#ifdef __cplusplus
}
#endif

#define MEM_BASE (g_recomp_mem)
#define MEM8(a) (*(uint8_t*)(MEM_BASE + (uint32_t)(a)))
#define MEM16(a) (*(uint16_t*)(MEM_BASE + (uint32_t)(a)))
#define MEM32(a) (*(uint32_t*)(MEM_BASE + (uint32_t)(a)))
#define SMEM8(a) (*(int8_t*)(MEM_BASE + (uint32_t)(a)))
#define SMEM16(a) (*(int16_t*)(MEM_BASE + (uint32_t)(a)))
#define SMEM32(a) (*(int32_t*)(MEM_BASE + (uint32_t)(a)))

#define LO8(r) ((uint8_t)(r))
#define LO16(r) ((uint16_t)(r))
#define SET_LO8(r, v) ((r) = ((uint32_t)(r) & 0xFFFFFF00u) | (uint32_t)(uint8_t)(v))
#define SET_LO16(r, v) ((r) = ((uint32_t)(r) & 0xFFFF0000u) | (uint32_t)(uint16_t)(v))

#define PUSH32(sp, v) \
  do {                \
    (sp) -= 4u;       \
    MEM32(sp) = (uint32_t)(v); \
  } while (0)
#define POP32_VAL(sp) (MEM32(((sp) += 4u) - 4u))

// Flag bookkeeping used by the generated bodies.
#define FK_NONE 0u
#define FK_TEST 1u
#define FK_CMP 2u
#define FK_ADD 3u
#define FK_INC 4u
#define FK_NARROW(kind, bits) (kind)

#define TEST_Z(a, b) (((uint32_t)(a) & (uint32_t)(b)) == 0u)
#define TEST_NZ(a, b) (((uint32_t)(a) & (uint32_t)(b)) != 0u)
#define CMP_A(a, b) ((uint32_t)(a) > (uint32_t)(b))
#define CMP_B(a, b) ((uint32_t)(a) < (uint32_t)(b))

// The generated body opens with these hooks. Coverage counters are the only
// effect; behaviour stays identical to the lifted x86.
#define RECOMP_REGS_LOCALS
#define RECOMP_ENTER(addr) \
  do {                     \
    ++g_recomp_entries;    \
  } while (0)
#define RECOMP_BACKEDGE() \
  do {                    \
    ++g_recomp_backedges; \
  } while (0)
#define RECOMP_FLAGS_OUT()
#define RECOMP_REGS_OUT()
