// Runtime side of the lifted PC code. The adapter performs the cdecl call the
// original x86 would receive: a NUL-terminated string in guest memory, a return
// address and one stack argument, then reads EAX.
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

// Guest layout used by the adapter. Everything lives in the first 2 MiB.
static const uint32_t kGuestString = 0x00100000u;
static const uint32_t kGuestStackTop = 0x00200000u;
static const uint32_t kGuestRegion = 0x04000000u;  // 64 MiB

extern "C" int ds2_aot_init(void) {
  if (g_recomp_mem != nullptr) return 0;
#ifdef _WIN32
  void* memory = VirtualAlloc(nullptr, kGuestRegion, MEM_COMMIT | MEM_RESERVE,
                              PAGE_READWRITE);
  if (memory == nullptr) return -1;
  g_recomp_mem = static_cast<uint8_t*>(memory);
#else
  void* memory = mmap(nullptr, kGuestRegion, PROT_READ | PROT_WRITE,
                      MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (memory == MAP_FAILED) return -1;
  g_recomp_mem = static_cast<uint8_t*>(memory);
#endif
  return 0;
}

extern "C" void sub_007423C0(void);  // lifted from the PC build

extern "C" uint32_t ds2_aot_keyhash(const char* text) {
  if (text == nullptr) return 0xFFFFFFFFu;
  if (ds2_aot_init() != 0) return 0xFFFFFFFEu;
  size_t length = std::strlen(text);
  if (length >= 65536) return 0xFFFFFFFDu;
  std::memcpy(g_recomp_mem + kGuestString, text, length + 1);

  // cdecl frame built bottom-up: argument first, then the return address, so
  // at the callee entry [esp] is the return address and [esp + 4] the argument.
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
