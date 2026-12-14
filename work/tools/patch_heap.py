from pathlib import Path

p = Path(r'F:\DS2-Android-DSH\work\aot\startup_harness.cpp')
t = p.read_text(encoding='utf-8')

t = t.replace('#include <cstring>\n#include <string>',
              '#include <cstring>\n#include <string>\n#include <unordered_map>')

t = t.replace('uint32_t g_heap_next = kHeapBase;',
              'uint32_t g_heap_next = kHeapBase;\nstd::unordered_map<uint32_t, uint32_t> g_alloc_size;')

t = t.replace('''  uint32_t result = g_heap_next;
  g_heap_next += aligned;
  return result;''',
              '''  uint32_t result = g_heap_next;
  g_heap_next += aligned;
  g_alloc_size[result] = aligned;
  return result;''')

t = t.replace('''  if (name == "HeapCreate") return ret(kHeapBase);
  if (name == "HeapDestroy") return ret(1);
  if (name == "HeapAlloc") return ret(alloc_guest(a2 == 0 ? 64 : a2));
  if (name == "HeapFree") return ret(1);
  if (name == "HeapReAlloc") return ret(alloc_guest(a3 == 0 ? 64 : a3));''',
              '''  if (name == "GetProcessHeap") return ret(kHeapBase);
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
  }''')

p.write_text(t, encoding='utf-8')
print('patched heap tracking')
