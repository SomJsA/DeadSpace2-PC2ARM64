// Host verification of the lifted PC function.
//
// The APK compiles the exact same generated C (work/build/aot/keyhash_body.c)
// into libds2core.so; this test runs it on the host first, compares it with an
// independent sdbm implementation and with keys that exist in the real packs.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

extern "C" uint32_t ds2_aot_keyhash(const char* text);
extern "C" uint32_t ds2_aot_lifted_entries(void);
extern "C" uint32_t ds2_aot_lifted_backedges(void);
extern "C" uint32_t eax;  // guest register file, exposed for evidence

namespace {

struct Vector {
  const char* name;
  uint32_t expected;
};

// Asset names found in the executable whose sdbm key is present in the user's
// packs. Used only as verification vectors, never as data.
const Vector kKnown[] = {
    {"mpskins.lua", 0xb5b3941du},
    {"player_upgrades.lua", 0x9b597f7fu},
    {"text\\localetable.txt", 0x78e854c7u},
    {"global_assets\\global_assets\\ds_assets\\player_cct\\player_bnk.str",
     0x80fcbd07u},
};

uint32_t reference_sdbm(const char* text) {
  uint32_t hash = 0;
  for (const unsigned char* p = reinterpret_cast<const unsigned char*>(text);
       *p != 0; ++p) {
    uint32_t c = *p;
    if (c >= 'A' && c <= 'Z') c += 32;
    hash = hash * 65599u + c;
  }
  return hash;
}

struct TestResult {
  std::string name;
  std::string expected;
  std::string actual;
  bool pass;
};

std::vector<TestResult> g_tests;

void expect(const char* name, const std::string& expected,
            const std::string& actual, bool pass) {
  g_tests.push_back({name, expected, actual, pass});
}

std::string hex32(uint32_t value) {
  char buffer[16];
  std::snprintf(buffer, sizeof(buffer), "0x%08x", value);
  return buffer;
}

void run() {
  for (const Vector& vector : kKnown) {
    const uint32_t got = ds2_aot_keyhash(vector.name);
    expect((std::string("known_vector:") + vector.name).c_str(),
           hex32(vector.expected), hex32(got), got == vector.expected);
  }

  expect("empty_string", "0x00000000", hex32(ds2_aot_keyhash("")),
         ds2_aot_keyhash("") == 0u);
  expect("case_folding", hex32(kKnown[0].expected),
         hex32(ds2_aot_keyhash("MPSKINS.LUA")),
         ds2_aot_keyhash("MPSKINS.LUA") == kKnown[0].expected);

  // Property test against an independent implementation.
  uint32_t state = 0xC0FFEE01u;
  int mismatches = 0;
  const char alphabet[] =
      "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./\\-";
  char buffer[160];
  for (int round = 0; round < 5000; ++round) {
    state = state * 1664525u + 1013904223u;
    const int length = static_cast<int>((state >> 16) % 128u);
    for (int i = 0; i < length; ++i) {
      state = state * 1664525u + 1013904223u;
      buffer[i] = alphabet[(state >> 8) % (sizeof(alphabet) - 1)];
    }
    buffer[length] = 0;
    const uint32_t got = ds2_aot_keyhash(buffer);
    const uint32_t want = reference_sdbm(buffer);
    if (got != want) {
      ++mismatches;
      if (mismatches <= 3)
        std::printf("mismatch %s got=%s want=%s\n", buffer, hex32(got).c_str(),
                    hex32(want).c_str());
    }
  }
  expect("property_5000_strings", "0 mismatches", std::to_string(mismatches),
         mismatches == 0);

  // A long path-like input exercises the loop bound.
  std::string long_name(1023, 'A');
  long_name += ".str";
  expect("long_input", hex32(reference_sdbm(long_name.c_str())),
         hex32(ds2_aot_keyhash(long_name.c_str())),
         ds2_aot_keyhash(long_name.c_str()) == reference_sdbm(long_name.c_str()));

  expect("module_loaded", "guest entries > 0",
         std::to_string(ds2_aot_lifted_entries()),
         ds2_aot_lifted_entries() > 0u);
  expect("loop_backedges", "guest backedges > 0",
         std::to_string(ds2_aot_lifted_backedges()),
         ds2_aot_lifted_backedges() > 0u);
}

int write_json(const char* path) {
  FILE* f = std::fopen(path, "wb");
  if (!f) return 1;
  int failed = 0;
  for (const auto& t : g_tests)
    if (!t.pass) ++failed;
  std::fprintf(f, "{\n  \"module\": \"libds2core.so (AOT part)\",\n");
  std::fprintf(f, "  \"lifted_function\": \"0x007423C0\",\n");
  std::fprintf(f, "  \"guest_entries\": %u,\n", ds2_aot_lifted_entries());
  std::fprintf(f, "  \"guest_backedges\": %u,\n", ds2_aot_lifted_backedges());
  std::fprintf(f, "  \"tests\": [\n");
  for (size_t i = 0; i < g_tests.size(); ++i) {
    const auto& t = g_tests[i];
    std::fprintf(f,
                 "    {\"name\": \"%s\", \"expected\": \"%s\", \"actual\": "
                 "\"%s\", \"pass\": %s}%s\n",
                 t.name.c_str(), t.expected.c_str(), t.actual.c_str(),
                 t.pass ? "true" : "false",
                 i + 1 == g_tests.size() ? "" : ",");
  }
  std::fprintf(f, "  ],\n  \"total\": %d,\n  \"failed\": %d\n}\n",
               static_cast<int>(g_tests.size()), failed);
  std::fclose(f);
  return failed;
}

}  // namespace

int main(int argc, char** argv) {
  run();
  int failed = 0;
  for (const auto& t : g_tests) {
    if (!t.pass) ++failed;
    std::printf("%s %-30s expected=%-12s actual=%s\n", t.pass ? "PASS" : "FAIL",
                t.name.c_str(), t.expected.c_str(), t.actual.c_str());
  }
  std::printf("%s: %d tests, %d failed; guest entries=%u backedges=%u\n",
              failed ? "AOT TEST FAILED" : "AOT TEST OK",
              static_cast<int>(g_tests.size()), failed,
              ds2_aot_lifted_entries(), ds2_aot_lifted_backedges());
  for (int i = 1; i + 1 < argc; ++i) {
    if (std::strcmp(argv[i], "--json") == 0) write_json(argv[i + 1]);
  }
  return failed == 0 ? 0 : 1;
}
