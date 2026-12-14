#include "ds2_core.h"

#include <algorithm>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <map>
#include <set>
#include <unordered_map>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#include <sys/stat.h>
#include <sys/types.h>
#else
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#endif

namespace ds2 {

const char* status_name(Status s) {
  switch (s) {
    case Status::Ok: return "ok";
    case Status::IoError: return "io_error";
    case Status::BadMagic: return "bad_magic";
    case Status::BadSize: return "bad_size";
    case Status::BadCount: return "bad_count";
    case Status::BadIndexEnd: return "bad_index_end";
    case Status::EntryOutOfRange: return "entry_out_of_range";
    case Status::Unseekable: return "unseekable";
    case Status::UnknownSize: return "unknown_size";
    case Status::InvalidArg: return "invalid_arg";
    case Status::NotAFrameContainer: return "not_a_frame_container";
  }
  return "unknown";
}

namespace {

uint32_t be32(const uint8_t* p) {
  return (static_cast<uint32_t>(p[0]) << 24) |
         (static_cast<uint32_t>(p[1]) << 16) |
         (static_cast<uint32_t>(p[2]) << 8) | static_cast<uint32_t>(p[3]);
}

uint32_t le32(const uint8_t* p) {
  return static_cast<uint32_t>(p[0]) | (static_cast<uint32_t>(p[1]) << 8) |
         (static_cast<uint32_t>(p[2]) << 16) |
         (static_cast<uint32_t>(p[3]) << 24);
}

uint32_t le16(const uint8_t* p) {
  return static_cast<uint32_t>(p[0]) | (static_cast<uint32_t>(p[1]) << 8);
}

void set_detail(std::string* detail, const char* text) {
  if (detail) *detail = text;
}

void set_detailf(std::string* detail, const char* fmt, long long a,
                 long long b) {
  if (!detail) return;
  char buf[256];
  std::snprintf(buf, sizeof(buf), fmt, a, b);
  *detail = buf;
}

// Exact read with retry on short reads. A zero-length read before the range is
// complete is an I/O error, not a silent truncation.
Status read_exact(Source& src, uint64_t offset, void* dst, size_t length,
                  std::string* detail) {
  uint8_t* p = static_cast<uint8_t*>(dst);
  size_t done = 0;
  while (done < length) {
    int64_t n = src.pread(p + done, static_cast<int64_t>(length - done),
                          offset + done);
    if (n < 0) {
      set_detail(detail, "pread failed");
      return Status::IoError;
    }
    if (n == 0) {
      set_detail(detail, "unexpected end of file during fixed read");
      return Status::IoError;
    }
    done += static_cast<size_t>(n);
  }
  return Status::Ok;
}

}  // namespace

// --- FileSource ----------------------------------------------------------

FileSource::FileSource(int fd, bool owns) : fd_(fd), owns_(owns), size_(-1) {
  if (fd_ < 0) return;
#ifdef _WIN32
  struct _stat64 st;
  if (_fstat64(fd_, &st) == 0) size_ = static_cast<int64_t>(st.st_size);
#else
  struct stat st;
  if (fstat(fd_, &st) == 0) size_ = static_cast<int64_t>(st.st_size);
#endif
}

FileSource::~FileSource() {
  if (owns_ && fd_ >= 0) {
#ifdef _WIN32
    _close(fd_);
#else
    close(fd_);
#endif
  }
}

int FileSource::open_read(const char* path) {
#ifdef _WIN32
  return _open(path, _O_RDONLY | _O_BINARY);
#else
  return open(path, O_RDONLY | O_CLOEXEC);
#endif
}

int64_t FileSource::pread(void* dst, int64_t len, uint64_t off) {
  if (fd_ < 0) return -1;
  if (len <= 0) return 0;
  uint8_t* p = static_cast<uint8_t*>(dst);
  int64_t done = 0;
  while (done < len) {
    int64_t want = len - done;
    if (want > (1 << 20)) want = 1 << 20;
#ifdef _WIN32
    if (_lseeki64(fd_, static_cast<__int64>(off + done), SEEK_SET) < 0)
      return done > 0 ? done : -1;
    int n = _read(fd_, p + done, static_cast<unsigned int>(want));
#else
    ssize_t n = ::pread(fd_, p + done, static_cast<size_t>(want),
                        static_cast<off_t>(off + done));
#endif
    if (n < 0) return done > 0 ? done : -1;
    if (n == 0) break;
    done += n;
  }
  return done;
}

// --- MemorySource --------------------------------------------------------

MemorySource::MemorySource(std::vector<uint8_t> bytes)
    : bytes_(std::move(bytes)) {}

int64_t MemorySource::size() const {
  if (has_reported_size_) return reported_size_;
  return static_cast<int64_t>(bytes_.size());
}

int64_t MemorySource::pread(void* dst, int64_t len, uint64_t off) {
  if (read_error_) return -1;
  if (len <= 0) return 0;
  if (off >= bytes_.size()) return 0;
  if (off >= fail_offset_) return -1;
  uint64_t avail = static_cast<uint64_t>(bytes_.size()) - off;
  uint64_t n = static_cast<uint64_t>(len);
  if (n > avail) n = avail;
  if (n > static_cast<uint64_t>(max_read_)) n = static_cast<uint64_t>(max_read_);
  // A read that would cross the injected fault boundary is truncated there;
  // the next call starts at the fault and reports an error.
  if (off + n > fail_offset_) n = fail_offset_ - off;
  if (n == 0) return 0;
  std::memcpy(dst, bytes_.data() + off, static_cast<size_t>(n));
  return static_cast<int64_t>(n);
}

// --- BIGH ----------------------------------------------------------------

Status parse_bigh(Source& src, PackInfo& out, std::string* detail) {
  out = PackInfo{};
  if (!src.seekable()) {
    set_detail(detail, "source is not random access");
    return Status::Unseekable;
  }
  int64_t file_size = src.size();
  if (file_size < 0) {
    set_detail(detail, "source does not report a size");
    return Status::UnknownSize;
  }
  out.file_size = static_cast<uint64_t>(file_size);
  if (file_size < 16) {
    set_detail(detail, "file is smaller than the 16-byte BIGH header");
    return Status::IoError;
  }

  uint8_t header[16];
  Status st = read_exact(src, 0, header, sizeof(header), detail);
  if (st != Status::Ok) return st;
  if (std::memcmp(header, "BIGH", 4) != 0) {
    set_detail(detail, "missing BIGH signature");
    return Status::BadMagic;
  }
  uint32_t declared_size = le32(header + 4);
  if (out.file_size <= 0xFFFFFFFFull && declared_size != out.file_size) {
    set_detailf(detail, "header byte count %lld does not match file size %lld",
                static_cast<long long>(declared_size),
                static_cast<long long>(out.file_size));
    return Status::BadSize;
  }
  uint32_t count = be32(header + 8);
  uint32_t index_end = be32(header + 12);
  if (count == 0) {
    set_detail(detail, "index declares zero entries");
    return Status::BadCount;
  }
  if (count > 1000000u) {
    set_detail(detail, "index entry count exceeds the sanity limit");
    return Status::BadCount;
  }
  uint64_t expected_end = 24ull + 12ull * count;
  if (expected_end != index_end) {
    set_detailf(detail, "index tail %lld does not equal 24 + 12 * %lld",
                static_cast<long long>(index_end),
                static_cast<long long>(count));
    return Status::BadIndexEnd;
  }
  if (index_end > out.file_size) {
    set_detailf(detail, "index tail %lld lies beyond the file size %lld",
                static_cast<long long>(index_end),
                static_cast<long long>(out.file_size));
    return Status::BadIndexEnd;
  }

  std::vector<uint8_t> index(static_cast<size_t>(count) * 12u);
  st = read_exact(src, 16, index.data(), index.size(), detail);
  if (st != Status::Ok) return st;

  out.entries.resize(count);
  uint64_t max_off = 0;
  for (uint32_t i = 0; i < count; ++i) {
    const uint8_t* row = index.data() + static_cast<size_t>(i) * 12u;
    Entry e;
    e.offset = be32(row);
    e.size = be32(row + 4);
    e.key = be32(row + 8);
    e.index = i;
    if (e.size == 0) {
      set_detailf(detail, "entry %lld has a zero payload size", i, 0);
      return Status::EntryOutOfRange;
    }
    if (e.offset < index_end) {
      set_detailf(detail, "entry %lld offset %lld points into the index", i,
                  static_cast<long long>(e.offset));
      return Status::EntryOutOfRange;
    }
    if (e.offset + static_cast<uint64_t>(e.size) > out.file_size) {
      set_detailf(detail, "entry %lld range %lld overruns the file", i,
                  static_cast<long long>(e.offset + e.size));
      return Status::EntryOutOfRange;
    }
    if (e.offset > max_off) {
      max_off = e.offset;
      out.max_offset_index = i;
    }
    out.entries[i] = e;
  }

  out.entry_count = count;
  out.index_end = index_end;

  std::unordered_map<uint32_t, uint32_t> counts;
  counts.reserve(count);
  for (const Entry& e : out.entries) ++counts[e.key];
  uint32_t groups = 0, excess = 0;
  for (const auto& kv : counts) {
    if (kv.second > 1) {
      ++groups;
      excess += kv.second - 1;
    }
  }
  out.duplicate_key_groups = groups;
  out.duplicate_key_excess = excess;
  return Status::Ok;
}

const Entry* find_first(const PackInfo& pack, uint32_t key) {
  for (const Entry& e : pack.entries)
    if (e.key == key) return &e;
  return nullptr;
}

std::vector<const Entry*> find_all(const PackInfo& pack, uint32_t key) {
  std::vector<const Entry*> out;
  for (const Entry& e : pack.entries)
    if (e.key == key) out.push_back(&e);
  return out;
}

namespace {

uint32_t first_duplicate_key(const PackInfo& pack) {
  std::unordered_map<uint32_t, uint32_t> counts;
  counts.reserve(pack.entries.size());
  for (const Entry& e : pack.entries) ++counts[e.key];
  for (const Entry& e : pack.entries) {
    auto it = counts.find(e.key);
    if (it != counts.end() && it->second > 1) return e.key;
  }
  return 0;
}

}  // namespace

std::vector<uint32_t> sample_indices(const PackInfo& pack) {
  std::set<uint32_t> picked;
  const uint32_t n = pack.entry_count;
  if (n == 0) return {};
  picked.insert(0);
  picked.insert(n / 2);
  picked.insert(n - 1);
  picked.insert(pack.max_offset_index);
  if (pack.duplicate_key_groups > 0) {
    uint32_t dup = first_duplicate_key(pack);
    for (const Entry& e : pack.entries)
      if (e.key == dup) picked.insert(e.index);
  }
  return std::vector<uint32_t>(picked.begin(), picked.end());
}

Status read_range(Source& src, uint64_t offset, uint32_t length,
                  std::vector<uint8_t>* out, std::string* detail) {
  out->clear();
  if (!src.seekable()) {
    set_detail(detail, "source is not random access");
    return Status::Unseekable;
  }
  if (length == 0) return Status::Ok;
  out->resize(length);
  Status st = read_exact(src, offset, out->data(), length, detail);
  if (st != Status::Ok) out->clear();
  return st;
}

Status read_sample(Source& src, const PackInfo& pack, const std::string& path,
                   uint32_t index, uint32_t max_len, Sample* out,
                   std::string* detail) {
  if (index >= pack.entries.size()) {
    set_detail(detail, "sample index outside the index table");
    return Status::InvalidArg;
  }
  const Entry& e = pack.entries[index];
  uint32_t len = e.size < max_len ? e.size : max_len;
  std::vector<uint8_t> data;
  Status st = read_range(src, e.offset, len, &data, detail);
  if (st != Status::Ok) return st;
  out->path = path;
  out->index = e.index;
  out->key32 = e.key;
  out->offset = e.offset;
  out->entry_size = e.size;
  out->length = len;
  out->crc32 = crc32_hex(crc32_update(0, data.data(), data.size()));
  out->sha256 = sha256_hex(data.data(), data.size());
  return Status::Ok;
}

// --- VP6 container -------------------------------------------------------

Status parse_vp6(Source& src, Vp6Info* out, std::string* detail) {
  *out = Vp6Info{};
  if (!src.seekable()) {
    set_detail(detail, "source is not random access");
    return Status::Unseekable;
  }
  int64_t file_size = src.size();
  if (file_size < 8) {
    set_detail(detail, "file is too small to hold one chunk header");
    return Status::NotAFrameContainer;
  }
  out->file_size = file_size;

  uint64_t pos = 0;
  bool have_mvhd = false;
  bool have_first_payload = false;
  uint64_t guard = 0;
  while (pos < static_cast<uint64_t>(file_size)) {
    if (++guard > 2000000ull) {
      set_detail(detail, "chunk chain is implausibly long");
      return Status::NotAFrameContainer;
    }
    uint8_t head[8];
    Status st = read_exact(src, pos, head, sizeof(head), detail);
    if (st != Status::Ok) return st;
    char fourcc[5] = {static_cast<char>(head[0]), static_cast<char>(head[1]),
                      static_cast<char>(head[2]), static_cast<char>(head[3]), 0};
    uint32_t chunk_size = le32(head + 4);
    if (chunk_size < 8) {
      set_detail(detail, "chunk size smaller than its header");
      return Status::NotAFrameContainer;
    }
    if (pos + chunk_size > static_cast<uint64_t>(file_size)) {
      set_detail(detail, "chunk overruns the end of the file");
      return Status::NotAFrameContainer;
    }
    if (out->first_chunks.size() < 6) {
      char buf[32];
      std::snprintf(buf, sizeof(buf), "%s:%u", fourcc, chunk_size);
      out->first_chunks.push_back(buf);
    }
    uint32_t payload = chunk_size - 8;
    if (std::memcmp(fourcc, "MVhd", 4) == 0) {
      have_mvhd = true;
      uint8_t mv[24] = {0};
      uint32_t take = payload < sizeof(mv) ? payload : sizeof(mv);
      if (take < 4) {
        set_detail(detail, "MVhd chunk is too small to hold a codec tag");
        return Status::NotAFrameContainer;
      }
      st = read_exact(src, pos + 8, mv, take, detail);
      if (st != Status::Ok) return st;
      std::memcpy(out->codec, mv, 4);
      out->codec[4] = 0;
      if (std::memcmp(mv, "vp60", 4) != 0 && std::memcmp(mv, "VP60", 4) != 0) {
        set_detail(detail, "MVhd codec tag is not VP6");
        return Status::NotAFrameContainer;
      }
      if (take >= 8) {
        out->width = le16(mv + 4);
        out->height = le16(mv + 6);
      }
      if (take >= 12) out->h8 = le32(mv + 8);
      if (take >= 16) out->h12 = le32(mv + 12);
      if (take >= 20) out->h16 = le32(mv + 16);
      if (take >= 24) out->h20 = le32(mv + 20);
      if (out->width == 0 || out->height == 0 || out->width > 8192 ||
          out->height > 8192) {
        set_detail(detail, "MVhd dimensions are out of range");
        return Status::NotAFrameContainer;
      }
    } else if (std::memcmp(fourcc, "MV0K", 4) == 0) {
      ++out->keyframe_count;
      if (!have_first_payload && payload > 0) {
        uint32_t take = payload < sizeof(out->first_payload)
                            ? payload
                            : sizeof(out->first_payload);
        st = read_exact(src, pos + 8, out->first_payload, take, detail);
        if (st != Status::Ok) return st;
        out->first_payload_len = take;
        have_first_payload = true;
      }
    } else if (std::memcmp(fourcc, "MV0F", 4) == 0) {
      ++out->frame_count;
      if (!have_first_payload && payload > 0) {
        uint32_t take = payload < sizeof(out->first_payload)
                            ? payload
                            : sizeof(out->first_payload);
        st = read_exact(src, pos + 8, out->first_payload, take, detail);
        if (st != Status::Ok) return st;
        out->first_payload_len = take;
        have_first_payload = true;
      }
    } else if (std::memcmp(fourcc, "SCHl", 4) == 0 ||
               std::memcmp(fourcc, "SCCl", 4) == 0 ||
               std::memcmp(fourcc, "SCDl", 4) == 0) {
      ++out->audio_chunk_count;
    }
    ++out->chunk_count;
    pos += chunk_size;
  }
  if (pos != static_cast<uint64_t>(file_size)) {
    set_detail(detail, "chunk chain does not end on the file boundary");
    return Status::NotAFrameContainer;
  }
  if (!have_mvhd) {
    set_detail(detail, "no MVhd header chunk");
    return Status::NotAFrameContainer;
  }
  if (out->keyframe_count == 0) {
    set_detail(detail, "no MV0K keyframe chunk");
    return Status::NotAFrameContainer;
  }
  return Status::Ok;
}

Status prefix_digest(Source& src, uint32_t length, std::string* sha256_hex_out,
                     std::string* detail) {
  int64_t size = src.size();
  uint32_t take = length;
  if (size >= 0 && static_cast<uint64_t>(take) > static_cast<uint64_t>(size))
    take = static_cast<uint32_t>(size);
  std::vector<uint8_t> data;
  Status st = read_range(src, 0, take, &data, detail);
  if (st != Status::Ok) return st;
  *sha256_hex_out = sha256_hex(data.data(), data.size());
  return Status::Ok;
}

}  // namespace ds2
