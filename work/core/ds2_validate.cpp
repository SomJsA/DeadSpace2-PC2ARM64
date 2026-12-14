#include "ds2_validate.h"

#include <cstdio>
#include <cstring>
#include <map>

namespace ds2 {
namespace {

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

}  // namespace

void validate_pack(Source& src, const std::string& name,
                   PackValidation* out, uint32_t sample_limit) {
  *out = PackValidation{};
  out->name = name;
  int64_t size = src.size();
  out->file_size = size < 0 ? 0 : static_cast<uint64_t>(size);
  out->status = parse_bigh(src, out->info, &out->detail);
  if (out->status != Status::Ok) return;

  for (uint32_t idx : sample_indices(out->info)) {
    Sample sample;
    std::string detail;
    Status st = read_sample(src, out->info, name, idx, sample_limit, &sample,
                            &detail);
    if (st != Status::Ok) {
      out->status = st;
      out->detail = "sample " + std::to_string(idx) + ": " + detail;
      return;
    }
    out->samples.push_back(sample);
  }

  if (out->info.duplicate_key_groups > 0) {
    std::map<uint32_t, uint32_t> counts;
    for (const Entry& e : out->info.entries) ++counts[e.key];
    for (const Entry& e : out->info.entries) {
      if (counts[e.key] > 1) {
        out->duplicate_lookup_key = e.key;
        break;
      }
    }
    out->duplicate_lookup_hits =
        static_cast<uint32_t>(find_all(out->info, out->duplicate_lookup_key).size());
  }
}

void validate_vp6(Source& src, const std::string& name, Vp6Validation* out) {
  *out = Vp6Validation{};
  out->name = name;
  out->file_size = src.size();
  out->status = parse_vp6(src, &out->info, &out->detail);
  if (out->status != Status::Ok) return;
  std::string detail;
  Status st = prefix_digest(src, 4096, &out->prefix_sha256, &detail);
  if (st != Status::Ok) {
    out->status = st;
    out->detail = "prefix digest: " + detail;
  }
}

void finish_report(ValidationReport* report) {
  report->total_entries = 0;
  report->total_duplicate_excess = 0;
  report->total_samples = 0;
  report->vp6_ok = 0;
  for (const PackValidation& p : report->packs) {
    report->total_entries += p.info.entry_count;
    report->total_duplicate_excess += p.info.duplicate_key_excess;
    report->total_samples += p.samples.size();
  }
  for (const Vp6Validation& v : report->vp6s)
    if (v.status == Status::Ok) ++report->vp6_ok;
}

bool write_validation_json(const ValidationReport& report, const char* path) {
  FILE* f = std::fopen(path, "wb");
  if (!f) return false;
  std::fprintf(f, "{\n  \"core\": \"ds2_core/1\",\n  \"game_dir\": \"%s\",\n",
               json_escape(report.game_dir).c_str());
  std::fprintf(f,
               "  \"totals\": {\"entries\": %llu, \"duplicate_key_excess\": "
               "%llu, \"dat_samples\": %llu, \"packs\": %d, \"vp6_files\": %d, "
               "\"vp6_ok\": %u},\n",
               static_cast<unsigned long long>(report.total_entries),
               static_cast<unsigned long long>(report.total_duplicate_excess),
               static_cast<unsigned long long>(report.total_samples),
               static_cast<int>(report.packs.size()),
               static_cast<int>(report.vp6s.size()), report.vp6_ok);
  std::fprintf(f, "  \"packs\": [\n");
  for (size_t i = 0; i < report.packs.size(); ++i) {
    const PackValidation& p = report.packs[i];
    std::fprintf(f,
                 "    {\"path\": \"%s\", \"status\": \"%s\", \"file_size\": "
                 "%llu, \"entry_count\": %u, \"index_end\": %u, "
                 "\"duplicate_key_excess\": %u, \"duplicate_key_groups\": %u, "
                 "\"max_offset_index\": %u, \"samples\": %d, "
                 "\"duplicate_lookup_key\": %u, \"duplicate_lookup_hits\": %u, "
                 "\"detail\": \"%s\"}%s\n",
                 json_escape(p.name).c_str(), status_name(p.status),
                 static_cast<unsigned long long>(p.file_size), p.info.entry_count,
                 p.info.index_end, p.info.duplicate_key_excess,
                 p.info.duplicate_key_groups, p.info.max_offset_index,
                 static_cast<int>(p.samples.size()), p.duplicate_lookup_key,
                 p.duplicate_lookup_hits, json_escape(p.detail).c_str(),
                 i + 1 == report.packs.size() ? "" : ",");
  }
  std::fprintf(f, "  ],\n  \"vp6\": [\n");
  for (size_t i = 0; i < report.vp6s.size(); ++i) {
    const Vp6Validation& v = report.vp6s[i];
    std::string chunks;
    for (size_t c = 0; c < v.info.first_chunks.size(); ++c) {
      if (c) chunks += ",";
      chunks += "\"" + json_escape(v.info.first_chunks[c]) + "\"";
    }
    std::fprintf(
        f,
        "    {\"path\": \"%s\", \"status\": \"%s\", \"file_size\": %lld, "
        "\"codec\": \"%s\", \"width\": %u, \"height\": %u, \"chunks\": %llu, "
        "\"keyframes\": %llu, \"frames\": %llu, \"audio_chunks\": %llu, "
        "\"h8\": %u, \"h12\": %u, \"h16\": %u, \"h20\": %u, "
        "\"first_chunks\": [%s], \"first_payload\": \"%s\", "
        "\"prefix_sha256\": \"%s\", \"detail\": \"%s\"}%s\n",
        json_escape(v.name).c_str(), status_name(v.status),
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
  for (const PackValidation& p : report.packs) {
    for (const Sample& s : p.samples) {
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

std::string format_validation_text(const ValidationReport& report) {
  std::string out;
  char line[512];
  for (const PackValidation& p : report.packs) {
    std::snprintf(line, sizeof(line),
                  "PACK|%s|%s|size=%llu|entries=%u|index_end=%u|"
                  "dup_excess=%u|dup_groups=%u|samples=%d|dup_key=%u|dup_hits=%u|%s\n",
                  p.name.c_str(), status_name(p.status),
                  static_cast<unsigned long long>(p.file_size),
                  p.info.entry_count, p.info.index_end,
                  p.info.duplicate_key_excess, p.info.duplicate_key_groups,
                  static_cast<int>(p.samples.size()), p.duplicate_lookup_key,
                  p.duplicate_lookup_hits, p.detail.c_str());
    out += line;
    if (!p.samples.empty()) {
      const Sample& s = p.samples[0];
      std::snprintf(line, sizeof(line),
                    "SAMPLE|%s|index=%u|offset=%llu|len=%u|crc32=%s|sha256=%s\n",
                    p.name.c_str(), s.index,
                    static_cast<unsigned long long>(s.offset), s.length,
                    s.crc32.c_str(), s.sha256.c_str());
      out += line;
    }
  }
  for (const Vp6Validation& v : report.vp6s) {
    std::snprintf(line, sizeof(line),
                  "VP6|%s|%s|%ux%u|chunks=%llu|key=%llu|frames=%llu|audio=%llu|%s\n",
                  v.name.c_str(), status_name(v.status), v.info.width,
                  v.info.height,
                  static_cast<unsigned long long>(v.info.chunk_count),
                  static_cast<unsigned long long>(v.info.keyframe_count),
                  static_cast<unsigned long long>(v.info.frame_count),
                  static_cast<unsigned long long>(v.info.audio_chunk_count),
                  v.detail.c_str());
    out += line;
  }
  std::snprintf(line, sizeof(line),
                "TOTAL|entries=%llu|dup_excess=%llu|dat_samples=%llu|"
                "packs=%d|vp6_files=%d|vp6_ok=%u\n",
                static_cast<unsigned long long>(report.total_entries),
                static_cast<unsigned long long>(report.total_duplicate_excess),
                static_cast<unsigned long long>(report.total_samples),
                static_cast<int>(report.packs.size()),
                static_cast<int>(report.vp6s.size()), report.vp6_ok);
  out += line;
  return out;
}

}  // namespace ds2
