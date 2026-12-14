// Host harness for the lifted startup chain.
//
// Loads the real 32-bit PE image into the guest address space, installs a host
// stub for every imported Windows service, dispatches to the lifted bodies and
// runs the PE entry point. It records how far the original startup code gets and
// stops with a diagnostic at the first unsupported target.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <string>
#include <unordered_map>
#include <vector>

#include <windows.h>

#include "recomp_types.h"
#include "startup_tables.h"

namespace {

FILE* g_log = nullptr;
bool g_discovery = false;
bool g_full_trace = false;
long g_unknown = 0;
FILE* g_missing = nullptr;
long g_guest_calls = 0;
long g_import_calls = 0;
std::string g_last_import = "none";
bool g_trace = true;

const uint32_t kStubBase = 0x0F000000u;
const uint32_t kStubStride = 16u;
const uint32_t kHeapBase = 0x08000000u;
const uint32_t kHeapTop = 0x0E000000u;
uint32_t g_heap_next = kHeapBase;
std::unordered_map<uint32_t, uint32_t> g_alloc_size;
uint32_t g_stack_top = 0x00200000u;

uint32_t g_last_error = 0;
struct DynStub {
  std::string name;
  uint32_t arg_bytes;
};
std::vector<DynStub> g_dyn_names;

uint32_t dyn_arg_bytes(const std::string& name) {
  if (name == "EncodePointer" || name == "DecodePointer" ||
      name == "GetProcAddress" || name == "GetModuleHandleA" ||
      name == "GetModuleHandleW" || name == "LoadLibraryA" ||
      name == "LoadLibraryW" || name == "FreeLibrary" ||
      name == "GetLastError" || name == "SetLastError") {
    return 4;
  }
  if (name == "GetProcAddress") return 8;
  if (name == "FlsAlloc" || name == "FlsFree") return 4;
  if (name == "FlsGetValue") return 4;
  if (name == "FlsSetValue") return 8;
  return 0;
}

uint32_t dyn_stub(const std::string& name) {
  for (size_t i = 0; i < g_dyn_names.size(); ++i) {
    if (g_dyn_names[i].name == name) {
      return 0x0E800000u + static_cast<uint32_t>(i) * 16u;
    }
  }
  if (g_dyn_names.size() >= 2048) return 0;
  g_dyn_names.push_back(DynStub{name, dyn_arg_bytes(name)});
  return 0x0E800000u + static_cast<uint32_t>(g_dyn_names.size() - 1) * 16u;
}
uint32_t g_tls[64] = {0};
uint32_t g_tls_next = 0;

uint32_t alloc_guest(uint32_t bytes) {
  uint32_t aligned = (bytes + 15u) & ~15u;
  if (g_heap_next + aligned >= kHeapTop) {
    std::fprintf(stderr, "harness: guest heap exhausted\n");
    std::abort();
  }
  uint32_t result = g_heap_next;
  g_heap_next += aligned;
  g_alloc_size[result] = aligned;
  return result;
}

const char* cstr(uint32_t guest) {
  static char buffer[256];
  std::snprintf(buffer, sizeof(buffer), "%s",
                reinterpret_cast<const char*>(g_recomp_mem + guest));
  return buffer;
}

uint32_t host_import(const RecompImport& imp) {
  ++g_import_calls;
  g_last_import = imp.name;
  if (g_trace && g_import_calls <= 400) {
    std::fprintf(g_log, "enter import %s a0=0x%08X a1=0x%08X\n",
                 imp.name, MEM32(esp + 4), MEM32(esp + 8));
    std::fflush(g_log);
  }
  const std::string name = imp.name;
  const char* dll = imp.dll;
  (void)dll;

  // Arguments are the first stack words of the cdecl call.
  const uint32_t a0 = MEM32(esp + 4);
  const uint32_t a1 = MEM32(esp + 8);
  const uint32_t a2 = MEM32(esp + 12);
  const uint32_t a3 = MEM32(esp + 16);

  auto ret = [&](uint32_t value) -> uint32_t {
    if (g_trace && g_import_calls <= 400) {
      std::fprintf(g_log,
                   "import %-28s(0x%08X,0x%08X,0x%08X) = 0x%08X [from 0x%08X "
                   "ebp=0x%08X ebp8=0x%08X]\n",
                   name.c_str(), a0, a1, a2, value, g_current_function, ebp,
                   MEM32(ebp + 8));
      std::fflush(g_log);
    }
    return value;
  };

  if (name == "GetStartupInfoA") {
    std::memset(g_recomp_mem + a0, 0, 68);
    MEM32(a0) = 68;
    return ret(0);
  }
  if (name == "GetModuleHandleA" || name == "GetModuleHandleW") {
    if (a0 == 0) return ret(0x00400000u);
    if (name.back() == 'W') {
      std::fprintf(g_log, "  module W \"%ls\"\n",
                   reinterpret_cast<const wchar_t*>(g_recomp_mem + a0));
    } else {
      std::fprintf(g_log, "  module A \"%s\"\n", cstr(a0));
    }
    std::fflush(g_log);
    return ret(0x7E000000u);
  }
  if (name == "LoadLibraryA" || name == "LoadLibraryW") {
    if (name.back() == 'W') {
      std::fprintf(g_log, "  load W \"%ls\"\n",
                   reinterpret_cast<const wchar_t*>(g_recomp_mem + a0));
    } else {
      std::fprintf(g_log, "  load A \"%s\"\n", cstr(a0));
    }
    std::fflush(g_log);
    return ret(0x7E000000u);
  }
  if (name == "GetProcAddress") {
    const std::string proc = cstr(a1);
    const uint32_t stub = dyn_stub(proc);
    std::fprintf(g_log, "  GetProcAddress(0x%08X, \"%s\") -> dyn 0x%08X\n", a0,
                 proc.c_str(), stub);
    std::fflush(g_log);
    return ret(stub);
  }
  if (name == "GetCommandLineA" || name == "GetCommandLineW") {
    const uint32_t text = alloc_guest(64);
    if (name.back() == 'W') {
      const wchar_t* wide = L"deadspace2.exe";
      std::memcpy(g_recomp_mem + text, wide, (std::wcslen(wide) + 1) * 2);
    } else {
      std::strcpy(reinterpret_cast<char*>(g_recomp_mem + text), "deadspace2.exe");
    }
    return ret(text);
  }
  if (name == "GetCurrentProcess" || name == "GetCurrentThread") {
    return ret(0xFFFFFFFFu);
  }
  if (name == "GetCurrentProcessId") return ret(1);
  if (name == "GetCurrentThreadId") return ret(1);
  if (name == "GetVersion") return ret(0x23F00206u);
  if (name == "EncodePointer" || name == "DecodePointer") return ret(a0);
  if (name == "FlsAlloc") return ret(g_tls_next++);
  if (name == "FlsSetValue") {
    if (a0 < 64) g_tls[a0] = a1;
    return ret(1);
  }
  if (name == "FlsGetValue") return ret(a0 < 64 ? g_tls[a0] : 0);
  if (name == "FlsFree") return ret(1);
  if (name == "GetLastError") return ret(g_last_error);
  if (name == "SetLastError") { g_last_error = a0; return ret(0); }
  if (name == "IsDebuggerPresent") return ret(0);
  if (name == "SetUnhandledExceptionFilter") return ret(0);
  if (name == "TerminateProcess") {
    std::fprintf(g_log, "import TerminateProcess(exit=%u) -> stopping\n", a1);
    std::fflush(g_log);
    std::abort();
  }
  if (name == "GetSystemTimeAsFileTime") {
    MEM32(a0) = 0; MEM32(a0 + 4) = 0; return ret(0);
  }
  if (name == "QueryPerformanceCounter") {
    MEM32(a0) = static_cast<uint32_t>(g_guest_calls); MEM32(a0 + 4) = 0;
    return ret(1);
  }
  if (name == "QueryPerformanceFrequency") {
    MEM32(a0) = 1000000u; MEM32(a0 + 4) = 0; return ret(1);
  }
  if (name == "GetTickCount" || name == "timeGetTime") return ret(1234u);
  if (name == "Sleep" || name == "timeBeginPeriod" || name == "timeEndPeriod") {
    return ret(0);
  }
  if (name == "GetProcessHeap") return ret(kHeapBase);
  if (name == "HeapCreate") return ret(kHeapBase);
  if (name == "HeapDestroy") return ret(1);
  if (name == "HeapAlloc") {
    const uint32_t size = a2 == 0 ? 64 : a2;
    return ret(alloc_guest(size));
  }
  if (name == "HeapFree") {
    g_alloc_size.erase(a2);
    return ret(1);
  }
  if (name == "HeapReAlloc") {
    const uint32_t size = a3 == 0 ? 64 : a3;
    const uint32_t copy = g_alloc_size.count(a2) ? g_alloc_size[a2] : 0;
    const uint32_t fresh = alloc_guest(size);
    if (copy > 0) {
      std::memcpy(g_recomp_mem + fresh, g_recomp_mem + a2,
                  copy < size ? copy : size);
    }
    g_alloc_size.erase(a2);
    return ret(fresh);
  }
  if (name == "HeapSize") {
    return ret(g_alloc_size.count(a1) ? g_alloc_size[a1] : 0xFFFFFFFFu);
  }
  if (name == "LocalAlloc") return ret(alloc_guest(a1 == 0 ? 64 : a1));
  if (name == "LocalFree") {
    g_alloc_size.erase(a0);
    return ret(0);
  }
  if (name == "VirtualAlloc") {
    if (a0 == 0) return ret(alloc_guest(a1 == 0 ? 4096 : a1));
    return ret(a0);
  }
  if (name == "VirtualFree") return ret(1);
  if (name == "TlsAlloc") return ret(g_tls_next++);
  if (name == "TlsSetValue") {
    if (a0 < 64) g_tls[a0] = a1;
    return ret(1);
  }
  if (name == "TlsGetValue") return ret(a0 < 64 ? g_tls[a0] : 0);
  if (name == "TlsFree") return ret(1);
  if (name == "InitializeCriticalSectionAndSpinCount" ||
      name == "InitializeCriticalSectionEx") {
    return ret(1);
  }
  if (name == "InitializeCriticalSection" || name == "DeleteCriticalSection" ||
      name == "EnterCriticalSection" || name == "LeaveCriticalSection") {
    return ret(0);
  }
  if (name == "InterlockedIncrement") {
    MEM32(a0) += 1;
    return ret(MEM32(a0));
  }
  if (name == "InterlockedDecrement") {
    MEM32(a0) -= 1;
    return ret(MEM32(a0));
  }
  if (name == "GetStdHandle") return ret(0xFFFFFFF0u);
  if (name == "GetFileType") return ret(0);
  if (name == "SetHandleCount") return ret(a0);
  if (name == "GetEnvironmentStringsA" || name == "GetEnvironmentStringsW") {
    const uint32_t block = alloc_guest(64);
    if (name.back() == 'W') {
      const wchar_t* wide = L"PATH=C:\\";
      std::memcpy(g_recomp_mem + block, wide, (std::wcslen(wide) + 1) * 2);
      MEM16(block + (std::wcslen(wide) + 1) * 2) = 0;
    } else {
      const char* narrow = "PATH=C:\\";
      std::strcpy(reinterpret_cast<char*>(g_recomp_mem + block), narrow);
      MEM8(block + std::strlen(narrow) + 1) = 0;
    }
    return ret(block);
  }
  if (name == "FreeEnvironmentStringsA" || name == "FreeEnvironmentStringsW") {
    return ret(1);
  }
  if (name == "GetModuleFileNameA" || name == "GetModuleFileNameW") {
    const char* text = "C:\\deadspace2.exe";
    for (size_t i = 0; i < std::strlen(text) && i + 1 < a2; ++i) {
      MEM8(a1 + static_cast<uint32_t>(i)) = static_cast<uint8_t>(text[i]);
    }
    if (a2 > 0) MEM8(a1 + static_cast<uint32_t>(std::strlen(text))) = 0;
    return ret(static_cast<uint32_t>(std::strlen(text)));
  }
  if (name == "RegCloseKey") return ret(0);  if (name == "GetSystemInfo") {
    std::memset(g_recomp_mem + a0, 0, 36);
    return ret(0);
  }
  if (name == "GetACP") return ret(1252);
  if (name == "IsValidCodePage") return ret(1);
  if (name == "GetCPInfo") {
    std::memset(g_recomp_mem + a1, 0, 20);
    return ret(1);
  }
  if (name == "GetOEMCP") return ret(437);
  if (name == "GetStringTypeA" || name == "GetStringTypeW") return ret(1);
  if (name == "LCMapStringW" || name == "LCMapStringA") return ret(0);
  if (name == "MessageBoxW" || name == "MessageBoxA") {
    std::fprintf(g_log, "import %s('%s') -> IDOK\n", name.c_str(),
                 a1 ? cstr(a1) : "");
    std::fflush(g_log);
    return ret(1);
  }
  if (name == "RegisterClassW" || name == "RegisterClassA") return ret(1);
  if (name == "CreateWindowExW" || name == "CreateWindowExA") return ret(0x00010001u);
  if (name == "FindWindowW" || name == "FindWindowA") return ret(0);
  if (name == "ShowWindow" || name == "SetForegroundWindow") return ret(1);
  if (name == "AdjustWindowRect") return ret(1);
  if (name == "GetSystemMetrics") return ret(640);
  if (name == "LoadCursorA" || name == "SetCursor" || name == "GetStockObject") {
    return ret(1);
  }
  if (name == "SetWindowsHookExA") return ret(1);
  if (name == "PeekMessageW" || name == "PeekMessageA") return ret(0);
  if (name == "DispatchMessageW" || name == "TranslateMessage") return ret(0);
  if (name == "GetForegroundWindow") return ret(0x00010001u);
  if (name == "timeGetDevCaps") {
    MEM32(a0) = 1; MEM32(a0 + 4) = 1;
    return ret(0);
  }
  if (name == "RegOpenKeyExA" || name == "RegOpenKeyExW" ||
      name == "RegQueryValueExA" || name == "RegQueryValueExW") {
    return ret(2);  // ERROR_FILE_NOT_FOUND
  }
  if (name == "RegCloseKey") return ret(0);
  if (name == "GetVersionExA" || name == "GetVersionExW") {
    MEM32(a0) = 0x0000009C;
    return ret(1);
  }
  if (name == "D3DPERF_SetOptions" || name == "D3DPERF_GetStatus") return ret(0);
  if (g_trace && g_import_calls <= 400) {
    std::fprintf(g_log, "import %-28s -> default 0\n", name.c_str());
    std::fflush(g_log);
  }
  return 0;
}

void resolver(uint32_t target) {
  ++g_guest_calls;
  if (g_trace && g_guest_calls <= 400) {
    std::fprintf(g_log, "call 0x%08X\n", target);
    std::fflush(g_log);
  }
  if (target >= kStubBase &&
      target < kStubBase + g_recomp_import_count * kStubStride) {
    const unsigned index = (target - kStubBase) / kStubStride;
    const uint32_t value = host_import(g_recomp_imports[index]);
    // stdcall import shims pop their arguments and the return address, exactly
    // as the real API would; cdecl imports report 0 and the lifted caller
    // cleans the arguments itself.
    esp += 4 + g_recomp_imports[index].arg_bytes;
    eax = value;
    return;
  }
  if (g_dyn_names.size() > 0 && target >= 0x0E800000u &&
      target < 0x0E800000u + g_dyn_names.size() * 16u) {
    const unsigned index = (target - 0x0E800000u) / 16u;
    RecompImport dyn{0, "dynamic", g_dyn_names[index].name.c_str(),
                     g_dyn_names[index].arg_bytes};
    const uint32_t value = host_import(dyn);
    esp += 4 + dyn.arg_bytes;
    eax = value;
    return;
  }
  for (unsigned i = 0; i < g_recomp_x87_count; ++i) {
    if (g_recomp_x87_functions[i] == target) {
      std::fprintf(stderr,
                   "harness: function 0x%08X uses x87 and is not modelled; "
                   "stopping instead of running it with wrong precision\n",
                   target);
      std::fflush(stderr);
      std::abort();
    }
  }
  for (unsigned i = 0; i < g_recomp_dispatch_count; ++i) {
    if (g_recomp_dispatch[i].address == target) {
      g_recomp_dispatch[i].fn();
      return;
    }
  }
  if (g_discovery) {
    ++g_unknown;
    if (g_missing != nullptr) {
      std::fprintf(g_missing, "0x%08X\n", target);
      std::fflush(g_missing);
    }
    if (g_unknown <= 200) {
      std::fprintf(g_log, "missing 0x%08X from 0x%08X (discovery no-op)\n",
                   target, g_current_function);
      std::fflush(g_log);
    }
    if (g_unknown >= 5000) {
      std::fprintf(stderr, "harness: discovery limit reached\n");
      std::abort();
    }
    esp += 4;  // pop the sentinel return address
    eax = 0;
    return;
  }
  std::fprintf(stderr,
               "harness: target 0x%08X is not lifted (called from 0x%08X); "
               "stopping\n",
               target, g_current_function);
  std::fflush(stderr);
  std::abort();
}

struct PeSection {
  uint32_t va, vsize, raw, raw_size;
};

bool load_image(const char* path) {
  FILE* file = std::fopen(path, "rb");
  if (!file) return false;
  std::fseek(file, 0, SEEK_END);
  const long size = std::ftell(file);
  std::fseek(file, 0, SEEK_SET);
  std::vector<uint8_t> image(static_cast<size_t>(size));
  if (std::fread(image.data(), 1, image.size(), file) != image.size()) {
    std::fclose(file);
    return false;
  }
  std::fclose(file);
  if (image.size() < 0x200) return false;
  uint32_t pe_offset = 0;
  std::memcpy(&pe_offset, image.data() + 0x3C, 4);
  if (pe_offset + 0x100 >= image.size()) return false;
  const uint8_t* nt = image.data() + pe_offset;
  if (std::memcmp(nt, "PE\0\0", 4) != 0) return false;
  const uint16_t sections = *reinterpret_cast<const uint16_t*>(nt + 6);
  const uint16_t optional_size = *reinterpret_cast<const uint16_t*>(nt + 20);
  const uint32_t size_of_headers =
      *reinterpret_cast<const uint32_t*>(nt + 24 + 60);
  const uint32_t kImageBase = 0x00400000u;
  std::memcpy(g_recomp_mem + kImageBase, image.data(),
              size_of_headers < image.size() ? size_of_headers : image.size());
  const uint8_t* section = nt + 24 + optional_size;
  for (int i = 0; i < sections; ++i, section += 40) {
    uint32_t vsize, va, raw_size, raw;
    std::memcpy(&vsize, section + 8, 4);
    std::memcpy(&va, section + 12, 4);
    std::memcpy(&raw_size, section + 16, 4);
    std::memcpy(&raw, section + 20, 4);
    if (kImageBase + va + vsize >= 0x04000000u) continue;
    const size_t copy = raw_size;
    if (raw + copy <= image.size()) {
      std::memcpy(g_recomp_mem + kImageBase + va, image.data() + raw, copy);
    }
    std::fprintf(g_log, "section va=0x%08X vsize=0x%08X raw=0x%08X\n", va,
                 vsize, raw_size);
  }
  return true;
}

LONG log_crash(EXCEPTION_POINTERS* info) {
  const ULONG_PTR* av = info->ExceptionRecord->ExceptionInformation;
  std::fprintf(stderr,
               "harness: CRASH code=0x%08X at=0x%p current_fn=0x%08X "
               "last_import=%s guest_calls=%ld access=%llu addr=0x%08llX\n",
               info->ExceptionRecord->ExceptionCode,
               info->ExceptionRecord->ExceptionAddress, g_current_function,
               g_last_import.c_str(), g_guest_calls,
               (unsigned long long)av[0], (unsigned long long)av[1]);
  std::fprintf(stderr, "guest base=%p module=%p\n", (void*)g_recomp_mem,
               (void*)GetModuleHandleW(nullptr));
  std::fflush(stderr);
  if (g_log) {
    std::fprintf(g_log,
                 "CRASH code=0x%08X at=0x%p current_fn=0x%08X last_import=%s "
                 "guest_calls=%ld\n",
                 info->ExceptionRecord->ExceptionCode,
                 info->ExceptionRecord->ExceptionAddress, g_current_function,
                 g_last_import.c_str(), g_guest_calls);
    std::fflush(g_log);
  }
  return EXCEPTION_EXECUTE_HANDLER;
}

}  // namespace


int main(int argc, char** argv) {
  const char* exe = argc > 1 ? argv[1] : "inputs/game/deadspace2.exe";
  const char* log_path = argc > 2 ? argv[2] : "work/build/aot/startup_trace.log";
  g_discovery = argc > 3 && std::strcmp(argv[3], "discover") == 0;
  g_full_trace = argc > 4 && std::strcmp(argv[4], "full") == 0;
  g_log = std::fopen(log_path, "wb");
  if (!g_log) g_log = stdout;

  if (ds2_aot_init_size(0x10000000u) != 0) {  // 256 MiB: image + heap + stubs
    std::fprintf(stderr, "harness: guest memory allocation failed\n");
    return 1;
  }
  if (!load_image(exe)) {
    std::fprintf(stderr, "harness: cannot load %s\n", exe);
    return 1;
  }

  // Install host stubs in every IAT slot the lift can call.
  for (unsigned i = 0; i < g_recomp_import_count; ++i) {
    const uint32_t stub = kStubBase + i * kStubStride;
    MEM32(g_recomp_imports[i].iat) = stub;
  }
  g_recomp_enter_hook = [](uint32_t address) {
    static const uint32_t watch[] = {0x01440790u, 0x0144186Eu, 0x0143CC3Bu,
                                     0x0143CC78u, 0x0143CB4Fu, 0x0143CAD4u,
                                     0x0142FF1Bu, 0x0143CF9Bu};
    if (g_full_trace) {
      std::fprintf(g_log, "entry 0x%08X esp=0x%08X\n", address, esp);
      std::fflush(g_log);
      return;
    }
    for (uint32_t w : watch) {
      if (w == address) {
        std::fprintf(g_log,
                     "enter 0x%08X esp=0x%08X [esp]=0x%08X [esp+4]=0x%08X "
                     "[esp+8]=0x%08X\n",
                     address, esp, MEM32(esp), MEM32(esp + 4), MEM32(esp + 8));
        std::fflush(g_log);
        break;
      }
    }
  };
  std::fprintf(g_log, "guest base=%p\n", (void*)g_recomp_mem);
  std::fflush(g_log);
  if (g_discovery) {
    g_missing = std::fopen("work/build/aot/startup/missing_targets.txt", "wb");
  }
  ds2_recomp_set_resolver(resolver);

  // cdecl entry: push a sentinel return address, then call the PE entry.
  esp = g_stack_top;
  esp -= 4;
  MEM32(esp) = 0xDEADBEEFu;
  std::fprintf(g_log, "entry 0x%08X stack 0x%08X\n", 0x01431D5Eu, esp);
  std::fflush(g_log);
  __try {
    resolver(0x01431D5Eu);
  } __except (log_crash(GetExceptionInformation())) {
    std::fclose(g_log);
    return 2;
  }
  std::fprintf(g_log,
               "entry returned: guest calls=%ld imports=%ld eax=0x%08X\n",
               g_guest_calls, g_import_calls, eax);
  std::fclose(g_log);
  return 0;
}
