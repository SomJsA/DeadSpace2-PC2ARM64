// JNI bridge: the Java layer only resolves Storage Access Framework documents
// and hands the raw file descriptors to the shared C++ core.
#include <jni.h>
#include <android/log.h>

#include <algorithm>
#include <string>
#include <vector>

#include "ds2_core.h"
#include "ds2_validate.h"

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
