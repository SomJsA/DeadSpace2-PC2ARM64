// Guest state shared by the leaf runtime, the startup harness and the APK.
#include "recomp_types.h"

#include <cstring>

#ifdef _WIN32
#include <windows.h>
#else
#include <sys/mman.h>
#endif

uint8_t* g_recomp_mem = nullptr;
uint32_t g_recomp_entries = 0;
uint32_t g_recomp_backedges = 0;
uint32_t eax, ebx, ecx, edx, esi, edi, ebp, esp;
uint64_t g_st_i64[8] = {0};

static uint32_t g_guest_region = 0x04000000u;  // 64 MiB by default

extern "C" int ds2_aot_init(void) { return ds2_aot_init_size(0x04000000u); }

extern "C" int ds2_aot_init_size(uint32_t bytes) {
  if (g_recomp_mem != nullptr) return 0;
  if (bytes < 0x01000000u) bytes = 0x01000000u;
  g_guest_region = bytes;
#ifdef _WIN32
  void* memory = VirtualAlloc(nullptr, g_guest_region, MEM_COMMIT | MEM_RESERVE,
                              PAGE_READWRITE);
  if (memory == nullptr) return -1;
  g_recomp_mem = static_cast<uint8_t*>(memory);
#else
  void* memory = mmap(nullptr, g_guest_region, PROT_READ | PROT_WRITE,
                      MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (memory == MAP_FAILED) return -1;
  g_recomp_mem = static_cast<uint8_t*>(memory);
#endif
  std::memset(g_recomp_mem, 0, g_guest_region);
  return 0;
}
