// Host integration test and validator for the DS2 data core.
//
//   ds2_host validate <game dir> [--json <report.json>]
//   ds2_host selftest <game dir> [--json <tests.json>]
//
// The same ds2_core.cpp is compiled into the Android module, so these tests
// exercise the exact code the APK runs.
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <vector>

#ifdef _WIN32
#include <windows.h>
#else
#include <dirent.h>
#endif

#include "ds2_core.h"
#include "ds2_validate.h"

namespace {

const char* kDatNames[] = {"DS2DAT0.DAT", "DS2DAT1.DAT", "DS2DAT6.DAT",
                           "DS2DAT7.DAT", "DS2DAT8.DAT", "DS2DAT9.DAT"};
const int kDatCount = 6;

std::string join(const std::string& a, const std::string& b) {
  if (a.empty()) return b;
  if (a.back() == '/' || a.back() == '\\') return a + b;
  return a + "/" + b;
}

std::string json_escape(const std::string& s) {
  std::string out;
  out.reserve(s.size() + 8);
  for (unsigned char c : s) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (c < 0x20) {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", c);
          out += buf;
        } else {
          out += static_cast<char>(c);
        }
    }
  }
  return out;
}

std::string hex(const uint8_t* data, size_t len) {
  static const char* kHex = "0123456789abcdef";
  std::string out;
  out.reserve(len * 2);
  for (size_t i = 0; i < len; ++i) {
    out += kHex[data[i] >> 4];
    out += kHex[data[i] & 0xF];
  }
  return out;
}

std::vector<std::string> list_vp6(const std::string& dir) {
  std::vector<std::string> out;
#ifdef _WIN32
  std::string pattern = join(dir, "*");
  WIN32_FIND_DATAA data;
  HANDLE h = FindFirstFileA(pattern.c_str(), &data);
  if (h == INVALID_HANDLE_VALUE) return out;
  do {
    if (data.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
    std::string name = data.cFileName;
    if (name.size() > 4) {
      std::string ext = name.substr(name.size() - 4);
      for (char& c : ext) c = static_cast<char>(tolower(static_cast<unsigned char>(c)));
      if (ext == ".vp6") out.push_back(name);
    }
  } while (FindNextFileA(h, &data));
  FindClose(h);
#else
  DIR* d = opendir(dir.c_str());
  if (!d) return out;
  while (struct dirent* e = readdir(d)) {
    std::string name = e->d_name;
    if (name.size() > 4) {
      std::string ext = name.substr(name.size() - 4);
      for (char& c : ext) c = static_cast<char>(tolower(static_cast<unsigned char>(c)));
      if (ext == ".vp6") out.push_back(name);
    }
  }
  closedir(d);
#endif
  std::sort(out.begin(), out.end());
  return out;
}

struct PackResult {
  std::string name;
  uint64_t file_size = 0;
  ds2::PackInfo info;
  ds2::Status status = ds2::Status::IoError;
  std::string detail;
  std::string open_error;
  std::vector<ds2::Sample> samples;
  uint32_t duplicate_lookup_hits = 0;
  uint32_t duplicate_lookup_key = 0;
};

struct Vp6Result {
  std::string name;
  int64_t file_size = 0;
  ds2::Vp6Info info;
  ds2::Status status = ds2::Status::IoError;
  std::string detail;
  std::string prefix_sha256;
};

struct Report {
  std::string game_dir;
  std::vector<PackResult> packs;
  std::vector<Vp6Result> vp6s;
  uint64_t total_entries = 0;
  uint64_t total_duplicate_excess = 0;
  uint64_t total_samples = 0;
};

int open_source(const std::string& path, ds2::FileSource** out,
                std::string* err) {
  int fd = ds2::FileSource::open_read(path.c_str());
  if (fd < 0) {
    *err = std::string("open failed: ") + std::strerror(errno);
    return -1;
  }
  *out = new ds2::FileSource(fd, true);
  return 0;
}

void validate_one_pack(const std::string& path, const std::string& name,
                       PackResult* out) {
  out->name = name;
  ds2::FileSource* src = nullptr;
  std::string err;
  if (open_source(path, &src, &err) != 0) {
    out->status = ds2::Status::IoError;
    out->detail = err;
    return;
  }
  out->file_size = static_cast<uint64_t>(src->size() < 0 ? 0 : src->size());
  out->status = ds2::parse_bigh(*src, out->info, &out->detail);
  if (out->status == ds2::Status::Ok) {
    std::vector<uint32_t> indices = ds2::sample_indices(out->info);
    for (uint32_t idx : indices) {
      ds2::Sample sample;
      std::string detail;
      ds2::Status st =
          ds2::read_sample(*src, out->info, name, idx, 65536, &sample, &detail);
      if (st != ds2::Status::Ok) {
        out->status = st;
        out->detail = "sample " + std::to_string(idx) + ": " + detail;
        break;
      }
      out->samples.push_back(sample);
    }
    // Prove duplicate keys are individually addressable by index.
    if (out->info.duplicate_key_groups > 0) {
      uint32_t dup_key = 0;
      std::map<uint32_t, uint32_t> counts;
      for (const auto& e : out->info.entries) counts[e.key]++;
      for (const auto& e : out->info.entries) {
        if (counts[e.key] > 1) {
          dup_key = e.key;
          break;
        }
      }
      out->duplicate_lookup_key = dup_key;
      out->duplicate_lookup_hits =
          static_cast<uint32_t>(ds2::find_all(out->info, dup_key).size());
    }
  }
  delete src;
}

void validate_one_vp6(const std::string& path, const std::string& name,
                      Vp6Result* out) {
  out->name = name;
  ds2::FileSource* src = nullptr;
  std::string err;
  if (open_source(path, &src, &err) != 0) {
    out->status = ds2::Status::IoError;
    out->detail = err;
    return;
  }
  out->file_size = src->size();
  out->status = ds2::parse_vp6(*src, &out->info, &out->detail);
  if (out->status == ds2::Status::Ok) {
    std::string detail;
    ds2::Status st = ds2::prefix_digest(*src, 4096, &out->prefix_sha256, &detail);
    if (st != ds2::Status::Ok) {
      out->status = st;
      out->detail = "prefix digest: " + detail;
    }
  }
  delete src;
}

Report run_validation(const std::string& dir) {
  Report report;
  report.game_dir = dir;
  for (int i = 0; i < kDatCount; ++i) {
    PackResult pr;
    validate_one_pack(join(dir, kDatNames[i]), kDatNames[i], &pr);
    report.total_entries += pr.info.entry_count;
    report.total_duplicate_excess += pr.info.duplicate_key_excess;
    report.total_samples += pr.samples.size();
    report.packs.push_back(std::move(pr));
  }
  std::string movies = join(join(dir, "movies"), "en");
  for (const std::string& name : list_vp6(movies)) {
    Vp6Result vr;
    validate_one_vp6(join(movies, name), name, &vr);
    report.vp6s.push_back(std::move(vr));
  }
  return report;
}

bool write_report(const Report& report, const char* path);  // fwd decl

// Runs the shared validation layer (the exact code the APK links) and writes
// the same JSON schema the app writes on the device.
ds2::ValidationReport run_shared_validation(const std::string& dir) {
  ds2::ValidationReport report;
  report.game_dir = dir;
  for (int i = 0; i < kDatCount; ++i) {
    ds2::PackValidation pv;
    std::string path = join(dir, kDatNames[i]);
    int fd = ds2::FileSource::open_read(path.c_str());
    if (fd < 0) {
      pv.name = kDatNames[i];
      pv.status = ds2::Status::IoError;
      pv.detail = std::string("open failed: ") + std::strerror(errno);
      report.packs.push_back(pv);
      continue;
    }
    ds2::FileSource src(fd, true);
    ds2::validate_pack(src, kDatNames[i], &pv);
    report.packs.push_back(pv);
  }
  std::string movies = join(join(dir, "movies"), "en");
  for (const std::string& name : list_vp6(movies)) {
    ds2::Vp6Validation vv;
    int fd = ds2::FileSource::open_read(join(movies, name).c_str());
    if (fd < 0) {
      vv.name = name;
      vv.status = ds2::Status::IoError;
      vv.detail = std::string("open failed: ") + std::strerror(errno);
      report.vp6s.push_back(vv);
      continue;
    }
    ds2::FileSource src(fd, true);
    ds2::validate_vp6(src, name, &vv);
    report.vp6s.push_back(vv);
  }
  ds2::finish_report(&report);
  return report;
}

bool write_report(const Report& report, const char* path) {
  FILE* f = std::fopen(path, "wb");
  if (!f) return false;
  std::fprintf(f, "{\n  \"core\": \"ds2_core/1\",\n  \"game_dir\": \"%s\",\n",
               json_escape(report.game_dir).c_str());
  std::fprintf(f, "  \"totals\": {\"entries\": %llu, \"duplicate_key_excess\": %llu, \"dat_samples\": %llu, \"packs\": %d, \"vp6_files\": %d},\n",
               static_cast<unsigned long long>(report.total_entries),
               static_cast<unsigned long long>(report.total_duplicate_excess),
               static_cast<unsigned long long>(report.total_samples),
               static_cast<int>(report.packs.size()),
               static_cast<int>(report.vp6s.size()));
  std::fprintf(f, "  \"packs\": [\n");
  for (size_t i = 0; i < report.packs.size(); ++i) {
    const PackResult& p = report.packs[i];
    std::fprintf(f,
                 "    {\"path\": \"%s\", \"status\": \"%s\", \"file_size\": %llu, "
                 "\"entry_count\": %u, \"index_end\": %u, "
                 "\"duplicate_key_excess\": %u, \"duplicate_key_groups\": %u, "
                 "\"max_offset_index\": %u, \"samples\": %d, "
                 "\"duplicate_lookup_key\": %u, \"duplicate_lookup_hits\": %u, "
                 "\"detail\": \"%s\"}%s\n",
                 json_escape(p.name).c_str(), ds2::status_name(p.status),
                 static_cast<unsigned long long>(p.file_size),
                 p.info.entry_count, p.info.index_end,
                 p.info.duplicate_key_excess, p.info.duplicate_key_groups,
                 p.info.max_offset_index, static_cast<int>(p.samples.size()),
                 p.duplicate_lookup_key, p.duplicate_lookup_hits,
                 json_escape(p.detail).c_str(),
                 i + 1 == report.packs.size() ? "" : ",");
  }
  std::fprintf(f, "  ],\n  \"vp6\": [\n");
  for (size_t i = 0; i < report.vp6s.size(); ++i) {
    const Vp6Result& v = report.vp6s[i];
    std::string chunks;
    for (size_t c = 0; c < v.info.first_chunks.size(); ++c) {
      if (c) chunks += ",";
      chunks += "\"" + json_escape(v.info.first_chunks[c]) + "\"";
    }
    std::fprintf(
        f,
        "    {\"path\": \"%s\", \"status\": \"%s\", \"file_size\": %lld, "
        "\"codec\": \"%s\", \"width\": %u, \"height\": %u, "
        "\"chunks\": %llu, \"keyframes\": %llu, \"frames\": %llu, "
        "\"audio_chunks\": %llu, \"h8\": %u, \"h12\": %u, \"h16\": %u, "
        "\"h20\": %u, \"first_chunks\": [%s], \"first_payload\": \"%s\", "
        "\"prefix_sha256\": \"%s\", \"detail\": \"%s\"}%s\n",
        json_escape(v.name).c_str(), ds2::status_name(v.status),
        static_cast<long long>(v.file_size), v.info.codec, v.info.width,
        v.info.height, static_cast<unsigned long long>(v.info.chunk_count),
        static_cast<unsigned long long>(v.info.keyframe_count),
        static_cast<unsigned long long>(v.info.frame_count),
        static_cast<unsigned long long>(v.info.audio_chunk_count), v.info.h8,
        v.info.h12, v.info.h16, v.info.h20, chunks.c_str(),
        hex(v.info.first_payload, v.info.first_payload_len).c_str(),
        v.prefix_sha256.c_str(), json_escape(v.detail).c_str(),
        i + 1 == report.vp6s.size() ? "" : ",");
  }
  std::fprintf(f, "  ],\n  \"samples\": [\n");
  bool first = true;
  for (const PackResult& p : report.packs) {
    for (const ds2::Sample& s : p.samples) {
      std::fprintf(f,
                   "%s    {\"path\": \"%s\", \"index\": %u, \"key32\": %u, "
                   "\"offset\": %llu, \"entry_size\": %u, \"length\": %u, "
                   "\"crc32\": \"%s\", \"sha256\": \"%s\"}",
                   first ? "" : ",\n", json_escape(s.path).c_str(), s.index,
                   s.key32, static_cast<unsigned long long>(s.offset),
                   s.entry_size, s.length, s.crc32.c_str(), s.sha256.c_str());
      first = false;
    }
  }
  std::fprintf(f, "\n  ]\n}\n");
  std::fclose(f);
  return true;
}

// --- self tests ----------------------------------------------------------

struct TestResult {
  std::string name;
  std::string expected;
  std::string actual;
  bool pass = false;
};

std::vector<TestResult> g_tests;

void expect(const char* name, const char* expected, const std::string& actual,
            bool pass) {
  TestResult t;
  t.name = name;
  t.expected = expected;
  t.actual = actual;
  t.pass = pass;
  g_tests.push_back(t);
}

void expect_status(const char* name, ds2::Status want, ds2::Status got,
                   const std::string& detail) {
  expect(name, ds2::status_name(want),
         std::string(ds2::status_name(got)) + (detail.empty() ? "" : " " + detail),
         want == got);
}

std::vector<uint8_t> read_prefix(const std::string& path, size_t limit) {
  std::vector<uint8_t> out;
  FILE* f = std::fopen(path.c_str(), "rb");
  if (!f) return out;
  out.resize(limit);
  size_t n = std::fread(out.data(), 1, limit, f);
  out.resize(n);
  std::fclose(f);
  return out;
}

void run_selftests(const std::string& dir) {
  const std::string dat0 = join(dir, "DS2DAT0.DAT");
  std::vector<uint8_t> base = read_prefix(dat0, 65536);
  if (base.size() < 30000) {
    expect("load_real_prefix", ">=30000 bytes", std::to_string(base.size()), false);
    return;
  }
  ds2::PackInfo real;
  {
    ds2::MemorySource src(base);
    src.set_reported_size(2145060192LL);
    std::string detail;
    ds2::Status st = ds2::parse_bigh(src, real, &detail);
    expect_status("baseline_memory_parse", ds2::Status::Ok, st, detail);
  }
  if (real.entry_count == 0) {
    expect("baseline_entries", "2188", "0", false);
    return;
  }
  expect("baseline_entry_count", "2188", std::to_string(real.entry_count),
         real.entry_count == 2188);
  expect("baseline_index_end", "26280", std::to_string(real.index_end),
         real.index_end == 26280);

  auto make = [&](ds2::MemorySource*& out) {
    out = new ds2::MemorySource(base);
    out->set_reported_size(2145060192LL);
  };

  {  // bad magic
    std::vector<uint8_t> bad = base;
    bad[0] = 'X';
    ds2::MemorySource src(bad);
    src.set_reported_size(2145060192LL);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_bad_magic", ds2::Status::BadMagic,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // declared size mismatch
    std::vector<uint8_t> bad = base;
    bad[4] = 0x00;
    ds2::MemorySource src(bad);
    src.set_reported_size(2145060192LL);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_bad_size", ds2::Status::BadSize,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // zero entries
    std::vector<uint8_t> bad = base;
    bad[8] = bad[9] = bad[10] = bad[11] = 0;
    ds2::MemorySource src(bad);
    src.set_reported_size(2145060192LL);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_zero_entries", ds2::Status::BadCount,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // impossible entry count (sanity limit)
    std::vector<uint8_t> bad = base;
    bad[8] = 0x01;
    bad[9] = 0x00;
    bad[10] = 0x00;
    bad[11] = 0x00;  // 16,777,216 entries
    ds2::MemorySource src(bad);
    src.set_reported_size(2145060192LL);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_huge_entries", ds2::Status::BadCount,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // index tail mismatch
    std::vector<uint8_t> bad = base;
    bad[12] ^= 0x01;
    ds2::MemorySource src(bad);
    src.set_reported_size(2145060192LL);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_bad_index_end", ds2::Status::BadIndexEnd,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // index tail beyond a truncated file
    std::vector<uint8_t> bad = base;
    uint32_t fixed_size = 24;
    bad[4] = static_cast<uint8_t>(fixed_size & 0xFF);
    bad[5] = 0;
    bad[6] = 0;
    bad[7] = 0;
    ds2::MemorySource src(bad);
    src.set_reported_size(24);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_truncated_index", ds2::Status::BadIndexEnd,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // entry points into the index
    std::vector<uint8_t> bad = base;
    bad[16] = 0;
    bad[17] = 0;
    bad[18] = 0;
    bad[19] = 0;
    ds2::MemorySource src(bad);
    src.set_reported_size(2145060192LL);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_entry_into_index", ds2::Status::EntryOutOfRange,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // entry overruns the declared file end
    std::vector<uint8_t> bad = base;
    uint32_t off = 0xFFFFFFFFu;
    bad[16] = 0xFF;
    bad[17] = 0xFF;
    bad[18] = 0xFF;
    bad[19] = 0xFF;
    (void)off;
    ds2::MemorySource src(bad);
    src.set_reported_size(2145060192LL);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_entry_overrun", ds2::Status::EntryOutOfRange,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // zero-length entry
    std::vector<uint8_t> bad = base;
    bad[20] = bad[21] = bad[22] = bad[23] = 0;
    ds2::MemorySource src(bad);
    src.set_reported_size(2145060192LL);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_zero_length_entry", ds2::Status::EntryOutOfRange,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // short reads must be retried, not treated as EOF
    ds2::MemorySource src(base);
    src.set_reported_size(2145060192LL);
    src.set_max_read(7);
    ds2::PackInfo info;
    std::string detail;
    expect_status("accept_short_reads", ds2::Status::Ok,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // short read that stops making progress is an I/O error
    ds2::MemorySource src(base);
    src.set_reported_size(2145060192LL);
    src.set_max_read(0);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_stalled_read", ds2::Status::IoError,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // non-seekable source
    ds2::MemorySource src(base);
    src.set_reported_size(2145060192LL);
    src.set_seekable(false);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_unseekable", ds2::Status::Unseekable,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // hard read error
    ds2::MemorySource src(base);
    src.set_reported_size(2145060192LL);
    src.set_read_error(true);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_read_error", ds2::Status::IoError,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // failure part way through the index
    ds2::MemorySource src(base);
    src.set_reported_size(2145060192LL);
    src.set_fail_offset(1000);
    ds2::PackInfo info;
    std::string detail;
    expect_status("reject_index_fault", ds2::Status::IoError,
                  ds2::parse_bigh(src, info, &detail), detail);
  }
  {  // missing file
    ds2::FileSource* src = nullptr;
    std::string err;
    int rc = open_source(join(dir, "DS2DAT_NO_SUCH_FILE.DAT"), &src, &err);
    expect("reject_missing_file", "open failure",
           rc == 0 ? "opened" : err, rc != 0);
  }
  {  // repeated open yields identical index and payload samples
    PackResult a, b;
    validate_one_pack(dat0, "DS2DAT0.DAT", &a);
    validate_one_pack(dat0, "DS2DAT0.DAT", &b);
    bool same = a.status == ds2::Status::Ok && b.status == ds2::Status::Ok &&
                a.info.entry_count == b.info.entry_count &&
                a.samples.size() == b.samples.size();
    if (same) {
      for (size_t i = 0; i < a.samples.size(); ++i)
        if (a.samples[i].sha256 != b.samples[i].sha256) same = false;
    }
    expect("repeat_open_stable", "identical", same ? "identical" : "differs",
           same);
  }
  {  // mutation fuzz: the parser must never crash or leave the file open
    ds2::MemorySource seed(base);
    seed.set_reported_size(2145060192LL);
    uint32_t state = 0x12345678u;
    int rejected = 0, accepted = 0;
    const int kRounds = 400;
    for (int i = 0; i < kRounds; ++i) {
      std::vector<uint8_t> mutated = base;
      for (int k = 0; k < 3; ++k) {
        state = state * 1664525u + 1013904223u;
        size_t pos = (state >> 8) % 26280u;
        mutated[pos] = static_cast<uint8_t>(state >> 24);
      }
      ds2::MemorySource src(mutated);
      src.set_reported_size(2145060192LL);
      ds2::PackInfo info;
      std::string detail;
      ds2::Status st = ds2::parse_bigh(src, info, &detail);
      if (st == ds2::Status::Ok) {
        ++accepted;
        // A mutated index that still parses must remain fully bounds-checked.
        for (const auto& e : info.entries) {
          if (e.offset + e.size > info.file_size) {
            expect("fuzz_bounds", "no overrun", "overrun", false);
            return;
          }
        }
      } else {
        ++rejected;
      }
    }
    expect("fuzz_no_crash", "no crash", std::to_string(kRounds) + " rounds, " +
                                              std::to_string(rejected) +
                                              " rejected, " +
                                              std::to_string(accepted) +
                                              " still valid",
           true);
  }
  {  // VP6 container: valid header
    const std::string vp6 = join(join(join(dir, "movies"), "en"), "bloopers.vp6");
    ds2::FileSource* src = nullptr;
    std::string err;
    if (open_source(vp6, &src, &err) == 0) {
      ds2::Vp6Info info;
      std::string detail;
      ds2::Status st = ds2::parse_vp6(*src, &info, &detail);
      expect_status("vp6_header_ok", ds2::Status::Ok, st, detail);
      expect("vp6_codec", "vp60", info.codec, std::strcmp(info.codec, "vp60") == 0);
      expect("vp6_dimensions", "320x240",
             std::to_string(info.width) + "x" + std::to_string(info.height),
             info.width == 320 && info.height == 240);
      delete src;
    } else {
      expect("vp6_header_ok", "open", err, false);
    }
  }
  {  // VP6: broken chunk size
    std::vector<uint8_t> head = read_prefix(
        join(join(join(dir, "movies"), "en"), "bloopers.vp6"), 128);
    if (head.size() >= 48) {
      size_t mv = 0;
      for (size_t i = 0; i + 4 <= head.size(); ++i)
        if (std::memcmp(head.data() + i, "MVhd", 4) == 0) {
          mv = i;
          break;
        }
      std::vector<uint8_t> bad = head;
      if (mv) {
        bad[mv + 4] = bad[mv + 5] = bad[mv + 6] = bad[mv + 7] = 0;
        ds2::MemorySource src(bad);
        ds2::Vp6Info info;
        std::string detail;
        expect_status("vp6_reject_bad_chunk", ds2::Status::NotAFrameContainer,
                      ds2::parse_vp6(src, &info, &detail), detail);
      }
    }
  }
  {  // VP6: file truncated by one byte (virtual size smaller than the data)
    const std::string vp6 = join(join(join(dir, "movies"), "en"), "bloopers.vp6");
    std::vector<uint8_t> whole = read_prefix(vp6, 1u << 20);
    if (whole.size() > 100000) {
      ds2::MemorySource mem(whole);
      mem.set_reported_size(static_cast<int64_t>(whole.size()) - 1);
      ds2::Vp6Info info;
      std::string detail;
      expect_status("vp6_reject_truncated", ds2::Status::NotAFrameContainer,
                    ds2::parse_vp6(mem, &info, &detail), detail);
    } else {
      expect("vp6_reject_truncated", "file readable", "short read", false);
    }
  }
}

int write_tests(const char* path) {
  FILE* f = std::fopen(path, "wb");
  if (!f) return 1;
  int failed = 0;
  for (const auto& t : g_tests)
    if (!t.pass) ++failed;
  std::fprintf(f, "{\n  \"tests\": [\n");
  for (size_t i = 0; i < g_tests.size(); ++i) {
    const auto& t = g_tests[i];
    std::fprintf(f,
                 "    {\"name\": \"%s\", \"expected\": \"%s\", \"actual\": "
                 "\"%s\", \"pass\": %s}%s\n",
                 json_escape(t.name).c_str(), json_escape(t.expected).c_str(),
                 json_escape(t.actual).c_str(), t.pass ? "true" : "false",
                 i + 1 == g_tests.size() ? "" : ",");
  }
  std::fprintf(f, "  ],\n  \"total\": %d,\n  \"failed\": %d\n}\n",
               static_cast<int>(g_tests.size()), failed);
  std::fclose(f);
  return failed;
}

void print_tests() {
  int failed = 0;
  for (const auto& t : g_tests) {
    if (!t.pass) ++failed;
    std::printf("%s %-28s expected=%-16s actual=%s\n", t.pass ? "PASS" : "FAIL",
                t.name.c_str(), t.expected.c_str(), t.actual.c_str());
  }
  std::printf("%s: %d tests, %d failed\n", failed ? "SELFTEST FAILED" : "SELFTEST OK",
              static_cast<int>(g_tests.size()), failed);
}

void print_report(const Report& report) {
  std::printf("game dir: %s\n", report.game_dir.c_str());
  for (const auto& p : report.packs) {
    std::printf(
        "%-12s %-6s size=%-11llu entries=%-5u index_end=%-6u dup_excess=%-3u "
        "groups=%-3u samples=%-2d %s\n",
        p.name.c_str(), ds2::status_name(p.status),
        static_cast<unsigned long long>(p.file_size), p.info.entry_count,
        p.info.index_end, p.info.duplicate_key_excess,
        p.info.duplicate_key_groups, static_cast<int>(p.samples.size()),
        p.detail.empty() ? "" : p.detail.c_str());
  }
  std::printf("total entries: %llu, duplicate key excess: %llu, dat samples: %llu\n",
              static_cast<unsigned long long>(report.total_entries),
              static_cast<unsigned long long>(report.total_duplicate_excess),
              static_cast<unsigned long long>(report.total_samples));
  int ok = 0;
  for (const auto& v : report.vp6s) {
    if (v.status == ds2::Status::Ok) ++ok;
    if (ok <= 3 || v.status != ds2::Status::Ok)
      std::printf("vp6 %-28s %-22s %ux%u chunks=%llu key=%llu frames=%llu audio=%llu\n",
                  v.name.c_str(), ds2::status_name(v.status), v.info.width,
                  v.info.height,
                  static_cast<unsigned long long>(v.info.chunk_count),
                  static_cast<unsigned long long>(v.info.keyframe_count),
                  static_cast<unsigned long long>(v.info.frame_count),
                  static_cast<unsigned long long>(v.info.audio_chunk_count));
  }
  std::printf("vp6 ok: %d / %d\n", ok, static_cast<int>(report.vp6s.size()));
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 3) {
    std::printf(
        "usage: ds2_host <validate|selftest> <game dir> [--json out.json]\n");
    return 2;
  }
  std::string command = argv[1];
  std::string dir = argv[2];
  const char* json_out = nullptr;
  for (int i = 3; i + 1 < argc; ++i)
    if (std::strcmp(argv[i], "--json") == 0) json_out = argv[i + 1];

  if (command == "validate") {
    Report report = run_validation(dir);
    print_report(report);
    if (json_out && !write_report(report, json_out)) {
      std::printf("failed to write %s\n", json_out);
      return 1;
    }
    for (const auto& p : report.packs)
      if (p.status != ds2::Status::Ok) return 1;
    return 0;
  }
  if (command == "validate-shared") {
    ds2::ValidationReport report = run_shared_validation(dir);
    std::string text = ds2::format_validation_text(report);
    std::fputs(text.c_str(), stdout);
    if (json_out && !ds2::write_validation_json(report, json_out)) {
      std::printf("failed to write %s\n", json_out);
      return 1;
    }
    for (const auto& p : report.packs)
      if (p.status != ds2::Status::Ok) return 1;
    return 0;
  }
  if (command == "selftest") {
    run_selftests(dir);
    print_tests();
    int failed = 0;
    for (const auto& t : g_tests)
      if (!t.pass) ++failed;
    if (json_out && write_tests(json_out) != 0) return 1;
    return failed == 0 ? 0 : 1;
  }
  std::printf("unknown command\n");
  return 2;
}
