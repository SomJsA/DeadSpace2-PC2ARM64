// Validation layer shared by the Windows host test and the Android JNI module.
// The APK and the host run byte-identical logic over the user's real data.
#pragma once

#include <string>
#include <vector>

#include "ds2_core.h"

namespace ds2 {

enum class FileKind : int { Dat = 0, Vp6 = 1 };

struct PackValidation {
  std::string name;
  uint64_t file_size = 0;
  PackInfo info;
  Status status = Status::IoError;
  std::string detail;
  std::vector<Sample> samples;
  uint32_t duplicate_lookup_key = 0;
  uint32_t duplicate_lookup_hits = 0;
};

struct Vp6Validation {
  std::string name;
  int64_t file_size = 0;
  Vp6Info info;
  Status status = Status::IoError;
  std::string detail;
  std::string prefix_sha256;
};

struct ValidationReport {
  std::string game_dir;
  std::vector<PackValidation> packs;
  std::vector<Vp6Validation> vp6s;
  uint64_t total_entries = 0;
  uint64_t total_duplicate_excess = 0;
  uint64_t total_samples = 0;
  uint32_t vp6_ok = 0;
};

// Parses the whole index, bounds-checks it, reads every verification sample and
// resolves a duplicate key by index when one exists. Never throws.
void validate_pack(Source& src, const std::string& name,
                   PackValidation* out, uint32_t sample_limit = 65536);

// Validates the chunk container, counts frames, and digests the first 4096
// bytes (the oracle's movie sample).
void validate_vp6(Source& src, const std::string& name, Vp6Validation* out);

// Aggregates totals after all files have been validated.
void finish_report(ValidationReport* report);

// One JSON document, written identically by the host test and the APK.
bool write_validation_json(const ValidationReport& report, const char* path);

// Human-readable ASCII summary for the log; the app translates the fields.
std::string format_validation_text(const ValidationReport& report);

}  // namespace ds2
