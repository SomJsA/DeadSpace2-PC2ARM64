// Runtime model for the lifted 32-bit x86 code.
//
// Registers are globals so a dispatch can enter any lifted body; per-function
// locals hold the x86 flag pack that the generated bodies pass around. Memory is
// one flat 32-bit guest space mapped through g_recomp_mem. Imports are resolved
// by the host through stub addresses installed in the guest IAT.
#pragma once

#include <stdint.h>
#include <stddef.h>
#include <string.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef union {
  uint8_t u8[16];
  int8_t i8[16];
  uint16_t u16[8];
  int16_t i16[8];
  uint32_t u32[4];
  int32_t i32[4];
  uint64_t u64[2];
  int64_t i64[2];
  float f32[4];
  double f64[2];
} RecompXmm;

typedef RecompXmm xmm_t;
extern uint8_t* g_recomp_mem;
#define FS_BASE ((uint32_t)0x00010000u)  /* fake TIB for fs:[...] accesses */
extern uint32_t g_recomp_entries;
extern uint32_t g_recomp_backedges;

extern uint32_t eax, ebx, ecx, edx, esi, edi, ebp, esp;
extern uint32_t g_flag_a, g_flag_b, g_flag_k, g_cf, g_df;
extern uint64_t g_st_i64[8];

int ds2_aot_init(void);
int ds2_aot_init_size(uint32_t bytes);

// Guest dispatch/imports. recomp_icall returns after running the target body or
// the host import stub; unknown targets abort with a diagnostic.
void recomp_call(uint32_t target);
void recomp_icall(uint32_t target);
void recomp_tail(uint32_t target);

// Flag helpers used by the checked lift (x86-32 semantics).
uint32_t recomp_carry(uint32_t kind, uint32_t a, uint32_t b, uint32_t cf);
uint32_t recomp_flags_sbb(uint32_t a, uint32_t b, uint32_t carry);
uint32_t recomp_flags_adc(uint32_t a, uint32_t b, uint32_t carry);
uint32_t recomp_flags_pack(uint32_t result, uint32_t cf, uint32_t of, uint32_t af);
uint32_t recomp_eflags(uint32_t kind, uint32_t a, uint32_t b, uint32_t cf, uint32_t df);
int recomp_cond(uint32_t kind, uint32_t a, uint32_t b, int cc);
int recomp_cond_cf(uint32_t kind, uint32_t a, uint32_t b, int cc, uint32_t cf);
void recomp_cpuid(void);
void ds2_recomp_set_current(uint32_t address);
void ds2_recomp_set_resolver(void (*resolver)(uint32_t));
extern uint32_t g_current_function;
extern void (*g_recomp_enter_hook)(uint32_t address);
int recomp_predicate(uint32_t kind, uint32_t a, uint32_t b, uint32_t cf, int cc);
uint32_t SSE_COMI(float a, float b);
uint32_t recomp_xchg32(uint32_t address, uint32_t value);
uint32_t recomp_cas32(uint32_t address, uint32_t expected, uint32_t desired);
uint32_t recomp_xadd32(uint32_t address, uint32_t value);
uint64_t void_cmpxchg8b(uint32_t address, uint64_t expected, uint64_t replacement,
                        uint32_t site);
int32_t sse_cvt_i32(double value, int truncate);
uint32_t FPU_CMP(double a, double b);
uint32_t recomp_eflags_setcf(uint32_t kind, uint32_t a, uint32_t b,
                             uint32_t cf, uint32_t df);
uint32_t recomp_parity(uint32_t value, uint32_t bits);
void void_lift_trap(uint32_t address, const char* instruction);
void recomp_x87_abort(uint32_t op);
double recomp_x87_abort_value(uint32_t op);

#ifdef __cplusplus
}
#endif

#define MEM_BASE (g_recomp_mem)
#define MEM8(a) (*(uint8_t*)(MEM_BASE + (uint32_t)(a)))
#define MEM16(a) (*(uint16_t*)(MEM_BASE + (uint32_t)(a)))
#define MEM32(a) (*(uint32_t*)(MEM_BASE + (uint32_t)(a)))
#define MEM64(a) (*(uint64_t*)(MEM_BASE + (uint32_t)(a)))
#define SMEM8(a) (*(int8_t*)(MEM_BASE + (uint32_t)(a)))
#define SMEM16(a) (*(int16_t*)(MEM_BASE + (uint32_t)(a)))
#define SMEM32(a) (*(int32_t*)(MEM_BASE + (uint32_t)(a)))
#define SMEM64(a) (*(int64_t*)(MEM_BASE + (uint32_t)(a)))
#define ADDR(a) ((void*)(MEM_BASE + (uint32_t)(a)))
#define MEMSET32(dst, value, count) \
  memset((void*)(dst), (int)(value), (size_t)(count))

#define LO8(r) ((uint8_t)(r))
#define LO16(r) ((uint16_t)(r))
#define HI8(r) ((uint8_t)((uint32_t)(r) >> 8))
#define SET_LO8(r, v) ((r) = ((uint32_t)(r) & 0xFFFFFF00u) | (uint32_t)(uint8_t)(v))
#define SET_HI8(r, v) \
  ((r) = ((uint32_t)(r) & 0xFFFF00FFu) | ((uint32_t)(uint8_t)(v) << 8))
#define SET_LO16(r, v) ((r) = ((uint32_t)(r) & 0xFFFF0000u) | (uint32_t)(uint16_t)(v))

#define PUSH32(sp, v)          \
  do {                         \
    (sp) -= 4u;                \
    MEM32(sp) = (uint32_t)(v); \
  } while (0)
#define POP32(sp, v)          \
  do {                        \
    (v) = MEM32(sp);          \
    (sp) += 4u;               \
  } while (0)
#define POP32_VAL(sp) (MEM32(((sp) += 4u) - 4u))

// Flag kind tags: the generated bodies compare these symbols, so their numeric
// values are private to this runtime.
#define FK_NONE 0u
#define FK_TEST 1u
#define FK_CMP 2u
#define FK_ADD 3u
#define FK_INC 4u
#define FK_EFLAGS 5u
#define FK_DEC 6u
#define FK_NARROW(kind, bits) ((kind) | ((uint32_t)(bits) << 8))

// Condition codes for recomp_cond()/recomp_cond_cf().
enum {
  CC_O = 0, CC_NO, CC_B, CC_AE, CC_E, CC_NE, CC_BE, CC_A,
  CC_S, CC_NS, CC_P, CC_NP, CC_L, CC_GE, CC_LE, CC_G
};

#define CMP_EQ(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_E)
#define CMP_NE(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_NE)
#define CMP_A(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_A)
#define CMP_AE(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_AE)
#define CMP_B(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_B)
#define CMP_BE(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_BE)
#define CMP_G(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_G)
#define CMP_GE(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_GE)
#define CMP_L(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_L)
#define CMP_LE(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_LE)
#define CMP_S(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_S)
#define CMP_NS(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_NS)
#define TEST_Z(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_E)
#define TEST_NZ(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_NE)
#define TEST_S(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_S)
#define TEST_NS(a, b) recomp_predicate(_flag_k, (a), (b), _cf, CC_NS)

// x87 is not modelled yet: any lifted x87 instruction stops the run with the
// instruction address so the gap is visible instead of silently wrong.
#define fp_push(v) recomp_x87_abort(0x00000001u)
#define fp_pop() recomp_x87_abort_value(0x00000002u)
#define fp_push_i16(v) recomp_x87_abort(0x00000003u)
#define fp_push_i32(v) recomp_x87_abort(0x00000004u)
#define fp_push_i64(v) recomp_x87_abort(0x00000005u)
#define fp_push_f32(v) recomp_x87_abort(0x00000006u)
#define fp_push_f64(v) recomp_x87_abort(0x00000007u)
#define fp_pop_f32(v) recomp_x87_abort(0x00000008u)
#define fp_pop_f64(v) recomp_x87_abort(0x00000009u)
#define fp_pop_i64(v) recomp_x87_abort(0x0000000Au)
#define fp_xch() recomp_x87_abort(0x0000000Bu)
#define CPUID() recomp_cpuid()
#define RECOMP_PF(v, bits) recomp_parity((v), (bits))

static inline RecompXmm xmm_ld(uint32_t address) {
  RecompXmm value;
  memcpy(&value, MEM_BASE + (uint32_t)address, sizeof(value));
  return value;
}
static inline void xmm_st(uint32_t address, RecompXmm value) {
  memcpy(MEM_BASE + (uint32_t)address, &value, sizeof(value));
}
static inline float sse_f32(uint32_t bits) {
  float value;
  memcpy(&value, &bits, sizeof(value));
  return value;
}
static inline uint32_t sse_bits(float value) {
  uint32_t bits;
  memcpy(&bits, &value, sizeof(bits));
  return bits;
}

// Per-function register locals: the GPRs are globals, the SSE file is volatile
// across calls and therefore local. Segment registers are unused by the lift but
// some bodies still move them.
#define RECOMP_REGS_LOCALS    \
  RecompXmm _xmm[16];         \
  double _st[8];              \
  uint32_t _fpu_cmp = 0;      \
  uint32_t _seg_gs = 0;       \
  uint32_t _seg_fs = 0;       \
  uint32_t _seg_es = 0;       \
  uint32_t _seg_ds = 0;       \
  uint32_t _seg_cs = 0;       \
  uint32_t _seg_ss = 0;

#define RECOMP_ENTER(addr)                     \
  do {                                         \
    ++g_recomp_entries;                        \
    ds2_recomp_set_current(addr);              \
    _flag_a = g_flag_a;                        \
    _flag_b = g_flag_b;                        \
    _flag_k = g_flag_k;                        \
    _cf = g_cf;                                \
    _df = (int)g_df;                           \
  } while (0)
#define RECOMP_BACKEDGE()  \
  do {                     \
    ++g_recomp_backedges;  \
  } while (0)
#define RECOMP_FLAGS_IN()   \
  do {                      \
    _flag_a = g_flag_a;     \
    _flag_b = g_flag_b;     \
    _flag_k = g_flag_k;     \
    _cf = g_cf;             \
  } while (0)
#define RECOMP_FLAGS_OUT()  \
  do {                      \
    g_flag_a = _flag_a;     \
    g_flag_b = _flag_b;     \
    g_flag_k = _flag_k;     \
    g_cf = _cf;             \
    g_df = (uint32_t)_df;   \
  } while (0)
#define RECOMP_REGS_OUT()
#define RECOMP_CALL(fn)        \
  do {                         \
    RECOMP_FLAGS_OUT();        \
    PUSH32(esp, 0xDEADBEEFu);  \
    (fn)();                    \
  } while (0)
#define RECOMP_ICALL(target)           \
  do {                                 \
    RECOMP_FLAGS_OUT();                \
    PUSH32(esp, 0xDEADBEEFu);          \
    recomp_icall((uint32_t)(target));  \
  } while (0)
#define RECOMP_ITAIL(target) recomp_tail((uint32_t)(target))
