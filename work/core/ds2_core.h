// DS2 Android candidate: portable core for reading the original PC BIGH packs
// and the VP6 movie containers. Used unchanged by the Windows host tests and
// by the Android ARM64 JNI module.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace ds2 {

enum class Status : int {
  Ok = 0,
  IoError = 1,
  BadMagic = 2,
  BadSize = 3,
  BadCount = 4,
  BadIndexEnd = 5,
  EntryOutOfRange = 6,
  Unseekable = 7,
  UnknownSize = 8,
  InvalidArg = 9,
  NotAFrameContainer = 10,
};

const char* status_name(Status s);

// Random-access byte source. Android passes the file descriptor obtained from
// the Storage Access Framework; Windows uses a CRT descriptor.
struct Source {
  virtual ~Source() = default;
  // Total size in bytes, or -1 when the source cannot report it.
  virtual int64_t size() const = 0;
  // Reads at most len bytes at absolute offset off. Returns the byte count
  // (>= 0) or -1 on error. A short read is legal.
  virtual int64_t pread(void* dst, int64_t len, uint64_t off) = 0;
  // False for sources that cannot seek (for example a stream).
  virtual bool seekable() const { return true; }
};

class FileSource : public Source {
 public:
  // Takes ownership when owns is true.
  explicit FileSource(int fd, bool owns = false);
  ~FileSource() override;
  int64_t size() const override { return size_; }
  int64_t pread(void* dst, int64_t len, uint64_t off) override;

  static int open_read(const char* path);
  int fd() const { return fd_; }

 private:
  int fd_;
  bool owns_;
  int64_t size_;
};

// In-memory source with fault injection for the host tests.
class MemorySource : public Source {
 public:
  explicit MemorySource(std::vector<uint8_t> bytes);

  // Fail every read that starts at or after fail_offset.
  void set_fail_offset(uint64_t off) { fail_offset_ = off; }
  // Never return more than this many bytes per call (short reads).
  void set_max_read(int64_t n) { max_read_ = n; }
  // Hide the real size; -1 means "unknown".
  void set_reported_size(int64_t n) { reported_size_ = n; has_reported_size_ = true; }
  void set_seekable(bool v) { seekable_ = v; }
  void set_read_error(bool v) { read_error_ = v; }

  int64_t size() const override;
  int64_t pread(void* dst, int64_t len, uint64_t off) override;
  bool seekable() const override { return seekable_; }

 private:
  std::vector<uint8_t> bytes_;
  uint64_t fail_offset_ = UINT64_MAX;
  int64_t max_read_ = INT64_MAX;
  int64_t reported_size_ = -1;
  bool has_reported_size_ = false;
  bool seekable_ = true;
  bool read_error_ = false;
};

// One BIGH index record. The on-disk fields are 32-bit big-endian; offsets are
// widened to 64 bits before any bounds check.
struct Entry {
  uint64_t offset;
  uint32_t size;
  uint32_t key;
  uint32_t index;
};

struct PackInfo {
  uint64_t file_size = 0;
  uint32_t entry_count = 0;
  uint32_t index_end = 0;
  uint32_t duplicate_key_excess = 0;
  uint32_t duplicate_key_groups = 0;
  uint32_t max_offset_index = 0;
  std::vector<Entry> entries;
};

// Parses and fully bounds-checks the BIGH header and index. The payload is not
// read here. On failure out is left in a consistent but incomplete state and
// detail receives a non-empty explanation.
Status parse_bigh(Source& src, PackInfo& out, std::string* detail);

const Entry* find_first(const PackInfo& pack, uint32_t key);
std::vector<const Entry*> find_all(const PackInfo& pack, uint32_t key);

// Index positions sampled for verification; mirrors the reference oracle:
// first, middle, last, the entry with the largest offset, and every entry that
// carries the first repeated key.
std::vector<uint32_t> sample_indices(const PackInfo& pack);

struct Sample {
  std::string path;
  uint32_t index = 0;
  uint32_t key32 = 0;
  uint64_t offset = 0;
  uint32_t entry_size = 0;
  uint32_t length = 0;
  std::string crc32;   // 8 lowercase hex digits
  std::string sha256;  // 64 lowercase hex digits
};

// Reads min(max_len, entry.size) bytes at entry.offset and hashes them.
Status read_sample(Source& src, const PackInfo& pack, const std::string& path,
                   uint32_t index, uint32_t max_len, Sample* out,
                   std::string* detail);

// Reads an exact range; short reads are retried until the range is covered.
Status read_range(Source& src, uint64_t offset, uint32_t length,
                  std::vector<uint8_t>* out, std::string* detail);

// --- VP6 movie container -------------------------------------------------
// The .vp6 files are a chunked container: 4-byte FourCC followed by a
// little-endian 32-bit size that includes the 8-byte chunk header. Observed
// chunks: MVhd (container/codec header), MV0K (keyframe), MV0F (inter frame),
// SCHl/SCCl/SCDl (audio side data).
struct Vp6Info {
  int64_t file_size = 0;
  uint64_t chunk_count = 0;
  uint64_t keyframe_count = 0;
  uint64_t frame_count = 0;
  uint64_t audio_chunk_count = 0;
  char codec[5] = {0, 0, 0, 0, 0};
  uint32_t width = 0;
  uint32_t height = 0;
  // Opaque fields 8..23 of the MVhd payload. Their meaning is not established
  // by this project, so they are reported verbatim instead of being named.
  uint32_t h8 = 0;
  uint32_t h12 = 0;
  uint32_t h16 = 0;
  uint32_t h20 = 0;
  std::vector<std::string> first_chunks;
  uint8_t first_payload[32] = {0};
  uint32_t first_payload_len = 0;
};

Status parse_vp6(Source& src, Vp6Info* out, std::string* detail);

// Hashes the first `length` bytes of the source (a prefix digest).
Status prefix_digest(Source& src, uint32_t length, std::string* sha256_hex,
                     std::string* detail);

// --- digest helpers ------------------------------------------------------
struct Sha256 {
  uint32_t state[8];
  uint64_t bitlen;
  uint8_t buffer[64];
  uint32_t buflen;
};

void sha256_init(Sha256* ctx);
void sha256_update(Sha256* ctx, const void* data, size_t len);
void sha256_final(Sha256* ctx, uint8_t out[32]);
std::string sha256_hex(const void* data, size_t len);

uint32_t crc32_update(uint32_t crc, const void* data, size_t len);
std::string crc32_hex(uint32_t crc);

}  // namespace ds2
