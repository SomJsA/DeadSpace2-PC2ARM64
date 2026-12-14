// JNI bridge: the Java layer only resolves Storage Access Framework documents
// and hands the raw file descriptors to the shared C++ core.
#include <jni.h>
#include <android/log.h>

#include <algorithm>
#include <cstdio>
#include <mutex>
#include <string>
#include <vector>

#include "ds2_core.h"
#include "ds2_validate.h"

// AOT part: the checked lift of the PC build's asset-name hash (0x007423C0).
extern "C" uint32_t ds2_aot_keyhash(const char* text);
extern "C" uint32_t ds2_aot_lifted_entries(void);
extern "C" uint32_t ds2_aot_lifted_backedges(void);

#define LOG_TAG "DS2PortNative"
#define LOGI(...) __android_log_print(ANDROID_LOG_INFO, LOG_TAG, __VA_ARGS__)

namespace {

std::string to_string(JNIEnv* env, jstring value) {
  if (value == nullptr) return std::string();
  const char* utf = env->GetStringUTFChars(value, nullptr);
  std::string out = utf == nullptr ? std::string() : std::string(utf);
  if (utf != nullptr) env->ReleaseStringUTFChars(value, utf);
  return out;
}

std::mutex g_state_mutex;
ds2::ValidationReport g_last_report;
bool g_have_report = false;

std::string hex32(uint32_t value) {
  char buffer[16];
  std::snprintf(buffer, sizeof(buffer), "0x%08x", value);
  return buffer;
}

}  // namespace

extern "C" JNIEXPORT jstring JNICALL
Java_io_github_ds2port_MainActivity_nativeValidate(
    JNIEnv* env, jclass /*clazz*/, jobjectArray names, jintArray fds,
    jintArray kinds, jstring json_path, jstring game_dir) {
  ds2::ValidationReport report;
  report.game_dir = to_string(env, game_dir);

  const jsize name_count = names == nullptr ? 0 : env->GetArrayLength(names);
  const jsize fd_count = fds == nullptr ? 0 : env->GetArrayLength(fds);
  const jsize kind_count = kinds == nullptr ? 0 : env->GetArrayLength(kinds);
  const jsize count = std::min(name_count, std::min(fd_count, kind_count));

  std::vector<jint> fd_values(static_cast<size_t>(count));
  std::vector<jint> kind_values(static_cast<size_t>(count));
  if (count > 0) {
    env->GetIntArrayRegion(fds, 0, count, fd_values.data());
    env->GetIntArrayRegion(kinds, 0, count, kind_values.data());
  }

  for (jsize i = 0; i < count; ++i) {
    jstring name_ref =
        static_cast<jstring>(env->GetObjectArrayElement(names, i));
    std::string name = to_string(env, name_ref);
    if (name_ref != nullptr) env->DeleteLocalRef(name_ref);

    const int fd = fd_values[static_cast<size_t>(i)];
    // FileSource takes ownership and closes the descriptor (including -1).
    ds2::FileSource source(fd, fd >= 0);
    if (kind_values[static_cast<size_t>(i)] == 0) {
      ds2::PackValidation pack;
      ds2::validate_pack(source, name, &pack);
      report.packs.push_back(pack);
    } else {
      ds2::Vp6Validation movie;
      ds2::validate_vp6(source, name, &movie);
      report.vp6s.push_back(movie);
    }
    LOGI("validated %s fd=%d pending=%d", name.c_str(), fd,
         static_cast<int>(count - i - 1));
  }

  ds2::finish_report(&report);
  {
    std::lock_guard<std::mutex> lock(g_state_mutex);
    g_last_report = report;
    g_have_report = true;
  }
  const std::string json = to_string(env, json_path);
  bool wrote = false;
  if (!json.empty()) wrote = ds2::write_validation_json(report, json.c_str());
  std::string text = ds2::format_validation_text(report);
  if (!json.empty() && !wrote) {
    text += "WARN|report_write_failed|" + json + "\n";
  }
  LOGI("validation done: packs=%d vp6=%d entries=%llu json=%s",
       static_cast<int>(report.packs.size()),
       static_cast<int>(report.vp6s.size()),
       static_cast<unsigned long long>(report.total_entries),
       wrote ? "written" : "not written");
  return env->NewStringUTF(text.c_str());
}

extern "C" JNIEXPORT jint JNICALL
Java_io_github_ds2port_MainActivity_nativeAotHash(JNIEnv* env, jclass /*clazz*/,
                                                  jstring text) {
  const std::string value = to_string(env, text);
  std::lock_guard<std::mutex> lock(g_state_mutex);
  const uint32_t key = ds2_aot_keyhash(value.c_str());
  LOGI("aot hash %s -> 0x%08x", value.c_str(), key);
  return static_cast<jint>(key);
}

extern "C" JNIEXPORT jstring JNICALL
Java_io_github_ds2port_MainActivity_nativeAotInfo(JNIEnv* env, jclass /*clazz*/) {
  char buffer[192];
  std::snprintf(buffer, sizeof(buffer),
                "function=0x007423C0|instructions=21|bytes=48|calls=0|traps=0|"
                "guest_entries=%u|guest_backedges=%u",
                ds2_aot_lifted_entries(), ds2_aot_lifted_backedges());
  return env->NewStringUTF(buffer);
}

// Uses the original hash to turn an asset name into the BIGH key, then resolves
// that key in the packs that the last validation read.
extern "C" JNIEXPORT jstring JNICALL
Java_io_github_ds2port_MainActivity_nativeAotResolve(JNIEnv* env,
                                                     jclass /*clazz*/,
                                                     jstring text) {
  const std::string name = to_string(env, text);
  std::lock_guard<std::mutex> lock(g_state_mutex);
  const uint32_t key = ds2_aot_keyhash(name.c_str());
  std::string out = name + "|" + hex32(key) + "|";
  if (!g_have_report) {
    out += "-1|no_validation";
    return env->NewStringUTF(out.c_str());
  }
  std::string hits;
  int count = 0;
  for (const ds2::PackValidation& pack : g_last_report.packs) {
    if (pack.status != ds2::Status::Ok) continue;
    for (const ds2::Entry& entry : pack.info.entries) {
      if (entry.key != key) continue;
      ++count;
      if (count <= 4) {
        if (!hits.empty()) hits += ",";
        char buffer[96];
        std::snprintf(buffer, sizeof(buffer), "%s#%u@%llu+%u",
                      pack.name.c_str(), entry.index,
                      static_cast<unsigned long long>(entry.offset),
                      entry.size);
        hits += buffer;
      }
    }
  }
  out += std::to_string(count) + "|" + (hits.empty() ? "-" : hits);
  LOGI("aot resolve %s -> %s", name.c_str(), out.c_str());
  return env->NewStringUTF(out.c_str());
}
