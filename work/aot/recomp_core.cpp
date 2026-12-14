// 32-bit x86 flag/memory model used by the checked lift, plus guest dispatch.
#include "recomp_types.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>

uint32_t g_flag_a = 0;
uint32_t g_flag_b = 0;
uint32_t g_flag_k = FK_NONE;
uint32_t g_cf = 0;
uint32_t g_df = 0;
uint32_t g_current_function = 0;
void (*g_recomp_enter_hook)(uint32_t address) = nullptr;

static void (*g_resolver)(uint32_t) = nullptr;

extern "C" void ds2_recomp_set_resolver(void (*resolver)(uint32_t)) {
  g_resolver = resolver;
}

extern "C" void ds2_recomp_set_current(uint32_t address) {
  g_current_function = address;
  if (g_recomp_enter_hook != nullptr) g_recomp_enter_hook(address);
}

static void unknown_target(uint32_t target, const char* kind) {
  std::fprintf(stderr,
               "recomp: unknown %s target 0x%08X (from 0x%08X); stopping\n",
               kind, target, g_current_function);
  std::fflush(stderr);
  std::abort();
}

extern "C" void recomp_call(uint32_t target) {
  if (g_resolver == nullptr) unknown_target(target, "call");
  g_resolver(target);
}

extern "C" void recomp_icall(uint32_t target) {
  if (g_resolver == nullptr) unknown_target(target, "indirect call");
  g_resolver(target);
}

extern "C" void recomp_tail(uint32_t target) {
  if (g_resolver == nullptr) unknown_target(target, "tail");
  g_resolver(target);
}

// ---------------------------------------------------------------- flags

static inline uint32_t parity32(uint32_t value) {
  value ^= value >> 16;
  value ^= value >> 8;
  value ^= value >> 4;
  return (~value) & 1u;  // 1 when the low byte has an even number of bits
}

static inline uint32_t pack_flags(uint32_t result, uint32_t cf, uint32_t of,
                                  uint32_t af) {
  uint32_t flags = 0x2u;  // reserved bit 1
  flags |= (cf & 1u);
  flags |= (parity32(result) << 2);
  flags |= ((af & 1u) << 4);
  flags |= (((result == 0) ? 1u : 0u) << 6);
  flags |= (((result >> 31) & 1u) << 7);
  flags |= ((of & 1u) << 11);
  return flags;
}

extern "C" uint32_t recomp_flags_pack(uint32_t result, uint32_t cf, uint32_t of,
                                      uint32_t af) {
  return pack_flags(result, cf, of, af);
}

extern "C" uint32_t recomp_flags_sbb(uint32_t a, uint32_t b, uint32_t carry) {
  uint64_t wide = static_cast<uint64_t>(b) + (carry & 1u);
  uint32_t result = a - static_cast<uint32_t>(wide);
  uint32_t cf = static_cast<uint64_t>(a) < wide ? 1u : 0u;
  uint32_t of = (((a ^ b) & (a ^ result)) >> 31) & 1u;
  return pack_flags(result, cf, of, 0);
}

extern "C" uint32_t recomp_flags_adc(uint32_t a, uint32_t b, uint32_t carry) {
  uint64_t wide = static_cast<uint64_t>(a) + b + (carry & 1u);
  uint32_t result = static_cast<uint32_t>(wide);
  uint32_t cf = (wide >> 32) != 0 ? 1u : 0u;
  uint32_t of = (((a ^ result) & (b ^ result)) >> 31) & 1u;
  return pack_flags(result, cf, of, 0);
}

extern "C" uint32_t recomp_carry(uint32_t kind, uint32_t a, uint32_t b,
                                 uint32_t cf) {
  uint32_t base = kind & 0xFFu;
  if (base == FK_EFLAGS) return a & 1u;
  if (base == FK_ADD || base == FK_INC) {
    uint64_t wide = static_cast<uint64_t>(a) + b + (cf & 1u);
    return (wide >> 32) != 0 ? 1u : 0u;
  }
  if (base == FK_TEST) return 0;
  return static_cast<uint64_t>(a) < static_cast<uint64_t>(b) + (cf & 1u) ? 1u
                                                                        : 0u;
}

extern "C" uint32_t recomp_eflags(uint32_t kind, uint32_t a, uint32_t b,
                                  uint32_t cf, uint32_t df) {
  uint32_t flags;
  if ((kind & 0xFFu) == FK_EFLAGS) {
    flags = a | 0x2u;
  } else {
    uint32_t result = ((kind & 0xFFu) == FK_TEST) ? (a & b) : (a - b);
    uint32_t cy = ((kind & 0xFFu) == FK_TEST) ? 0u : (a < b ? 1u : 0u);
    uint32_t of = ((kind & 0xFFu) == FK_TEST)
                      ? 0u
                      : ((((a ^ b) & (a ^ result)) >> 31) & 1u);
    flags = pack_flags(result, cy, of, 0);
  }
  flags |= 0x2u;                       // always set
  flags |= ((df & 1u) << 10);          // DF
  flags |= (1u << 9);                  // IF
  return flags;
}

extern "C" int recomp_predicate(uint32_t kind, uint32_t a, uint32_t b,
                                uint32_t cf, int cc) {
  uint32_t keys = kind & 0xFFu;
  uint32_t flags;
  if (keys == FK_EFLAGS) {
    flags = a;
  } else {
    uint32_t result;
    uint32_t cy;
    uint32_t of;
    if (keys == FK_TEST) {
      result = a & b;
      cy = 0;
      of = 0;
    } else if (keys == FK_ADD || keys == FK_INC) {
      uint64_t wide = static_cast<uint64_t>(a) + b;
      result = static_cast<uint32_t>(wide);
      cy = (wide >> 32) ? 1u : 0u;
      of = (((a ^ result) & (b ^ result)) >> 31) & 1u;
    } else {
      result = a - b;
      cy = a < b ? 1u : 0u;
      of = (((a ^ b) & (a ^ result)) >> 31) & 1u;
    }
    flags = pack_flags(result, cy, of, 0);
  }
  const uint32_t cf_bit = flags & 1u;
  const uint32_t pf_bit = (flags >> 2) & 1u;
  const uint32_t zf_bit = (flags >> 6) & 1u;
  const uint32_t sf_bit = (flags >> 7) & 1u;
  const uint32_t of_bit = (flags >> 11) & 1u;
  (void)cf;
  switch (cc) {
    case CC_O: return static_cast<int>(of_bit);
    case CC_NO: return static_cast<int>(of_bit ^ 1u);
    case CC_B: return static_cast<int>(cf_bit);
    case CC_AE: return static_cast<int>(cf_bit ^ 1u);
    case CC_E: return static_cast<int>(zf_bit);
    case CC_NE: return static_cast<int>(zf_bit ^ 1u);
    case CC_BE: return static_cast<int>(cf_bit | zf_bit);
    case CC_A: return static_cast<int>((cf_bit | zf_bit) ^ 1u);
    case CC_S: return static_cast<int>(sf_bit);
    case CC_NS: return static_cast<int>(sf_bit ^ 1u);
    case CC_P: return static_cast<int>(pf_bit);
    case CC_NP: return static_cast<int>(pf_bit ^ 1u);
    case CC_L: return static_cast<int>(sf_bit ^ of_bit);
    case CC_GE: return static_cast<int>(sf_bit ^ of_bit ^ 1u);
    case CC_LE: return static_cast<int>(zf_bit | (sf_bit ^ of_bit));
    case CC_G: return static_cast<int>((zf_bit | (sf_bit ^ of_bit)) ^ 1u);
    default: return 0;
  }
}

extern "C" int recomp_cond(uint32_t kind, uint32_t a, uint32_t b, int cc) {
  return recomp_predicate(kind, a, b, 0, cc);
}

extern "C" int recomp_cond_cf(uint32_t kind, uint32_t a, uint32_t b, int cc,
                              uint32_t cf) {
  return recomp_predicate(kind, a, b, cf, cc);
}

extern "C" void recomp_cpuid(void) {
  const uint32_t leaf = eax;
  if (leaf == 0) {
    eax = 1;
    ebx = 0x756E6547;  // "Genu"
    edx = 0x49656E69;  // "ineI"
    ecx = 0x6C65746E;  // "ntel"
    return;
  }
  if (leaf == 1) {
    eax = 0x000106A5;
    ebx = 0x00020800;
    ecx = 0x00000201;  // SSE3, SSSE3 present
    edx = 0x078BFBFF;  // FPU, TSC, CMOV, SSE, SSE2
    return;
  }
  if (leaf == 0x80000000u) {
    eax = 0x80000001u;
    ebx = 0;
    ecx = 0;
    edx = 0;
    return;
  }
  if (leaf == 0x80000001u) {
    eax = 0x000106A5;
    ebx = 0;
    ecx = 0;
    edx = 0x20000000u;  // NX (bit 20 of extended edx)
    return;
  }
  eax = 0;
  ebx = 0;
  ecx = 0;
  edx = 0;
}

extern "C" uint32_t SSE_COMI(float a, float b) {
  uint32_t flags = 0x2u;
  if (a != a || b != b) {  // unordered
    return flags | 0x1u | 0x4u | 0x40u;
  }
  if (a > b) return flags;
  if (a < b) return flags | 0x1u;
  return flags | 0x40u;  // equal
}

extern "C" uint32_t recomp_xchg32(uint32_t address, uint32_t value) {
  uint32_t old = MEM32(address);
  MEM32(address) = value;
  return old;
}

extern "C" uint32_t recomp_cas32(uint32_t address, uint32_t expected,
                                 uint32_t desired) {
  uint32_t old = MEM32(address);
  if (old == expected) MEM32(address) = desired;
  return old;
}

extern "C" uint32_t recomp_xadd32(uint32_t address, uint32_t value) {
  uint32_t old = MEM32(address);
  MEM32(address) = old + value;
  return old;
}

extern "C" uint64_t void_cmpxchg8b(uint32_t address, uint64_t expected,
                                   uint64_t replacement, uint32_t site) {
  (void)site;
  uint64_t old = MEM64(address);
  if (old == expected) MEM64(address) = replacement;
  return old;
}

extern "C" int32_t sse_cvt_i32(double value, int truncate) {
  (void)truncate;
  return static_cast<int32_t>(value);
}

extern "C" uint32_t recomp_eflags_setcf(uint32_t kind, uint32_t a,
                                        uint32_t b, uint32_t cf,
                                        uint32_t df) {
  if ((kind & 0xFFu) == FK_EFLAGS) {
    return (a & ~1u) | (cf & 1u);
  }
  return recomp_eflags(kind, a, b, cf, df);
}

extern "C" uint32_t recomp_parity(uint32_t value, uint32_t bits) {
  uint32_t v = value;
  if (bits < 32) v &= (1u << bits) - 1u;
  v ^= v >> 16;
  v ^= v >> 8;
  v ^= v >> 4;
  v &= 0xFu;
  return (0x9669u >> v) & 1u;
}

extern "C" uint32_t FPU_CMP(double a, double b) {
  (void)a;
  (void)b;
  return 0;
}

extern "C" void void_lift_trap(uint32_t address, const char* instruction) {
  std::fprintf(stderr, "recomp: lift trap at 0x%08X (%s); stopping\\n", address,
               instruction ? instruction : "");
  std::fflush(stderr);
  std::abort();
}

extern "C" double recomp_x87_abort_value(uint32_t op) {
  recomp_x87_abort(op);
  return 0.0;
}

extern "C" void recomp_x87_abort(uint32_t op) {
  std::fprintf(stderr,
               "recomp: x87 op %u at/after function 0x%08X is not modelled; "
               "stopping\n",
               op, g_current_function);
  std::fflush(stderr);
  std::abort();
}
