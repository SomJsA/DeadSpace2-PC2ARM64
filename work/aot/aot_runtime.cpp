// Adapter for the single lifted leaf function used by the APK (asset name hash).
#include "recomp_types.h"

#include <cstring>

extern "C" void sub_007423C0(void);  // lifted from the PC build

static const uint32_t kGuestString = 0x00100000u;
static const uint32_t kGuestStackTop = 0x00200000u;

extern "C" uint32_t ds2_aot_keyhash(const char* text) {
  if (text == nullptr) return 0xFFFFFFFFu;
  if (ds2_aot_init() != 0) return 0xFFFFFFFEu;
  size_t length = std::strlen(text);
  if (length >= 65536) return 0xFFFFFFFDu;
  std::memcpy(g_recomp_mem + kGuestString, text, length + 1);

  // cdecl frame: argument first, then the return address.
  esp = kGuestStackTop;
  esp -= 4;
  MEM32(esp) = kGuestString;
  esp -= 4;
  MEM32(esp) = 0xDEADBEEFu;
  eax = 0;
  sub_007423C0();
  return eax;
}

extern "C" uint32_t ds2_aot_lifted_entries(void) { return g_recomp_entries; }
extern "C" uint32_t ds2_aot_lifted_backedges(void) { return g_recomp_backedges; }
