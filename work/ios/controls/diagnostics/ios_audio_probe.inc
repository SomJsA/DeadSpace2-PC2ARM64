/* Summaries of delivered mixed PCM. No sample values are retained in the log. */
static AudioQueueTimelineRef timeline;
static _Atomic unsigned pcm_epoch, pcm_peak, pcm_edge_peak;
static _Atomic uint64_t pcm_frames, pcm_clips, pcm_edge_steps, pcm_inner_steps;
static struct {
    unsigned epoch;
    int left, right, valid;
} previous_pcm;

static unsigned distance_i16(int a, int b)
{
    int delta = a - b;
    return (unsigned)(delta < 0 ? -delta : delta);
}

static void update_peak(_Atomic unsigned *sum, unsigned peak)
{
    unsigned value = atomic_load_explicit(sum, memory_order_relaxed);
    while (peak > value && !atomic_compare_exchange_weak_explicit(
                sum, &value, peak, memory_order_relaxed, memory_order_relaxed)) {}
}

static void observe_pcm(const int16_t *samples, uint32_t count)
{
    unsigned epoch = atomic_load_explicit(&pcm_epoch, memory_order_relaxed);
    if (previous_pcm.epoch != epoch) {
        previous_pcm.epoch = epoch;
        previous_pcm.valid = 0;
    }
    unsigned peak = 0, edge_peak = 0, clips = 0, edge_steps = 0, inner_steps = 0;
    for (uint32_t i = 0; i < count; ++i) {
        int left = samples[2 * i], right = samples[2 * i + 1];
        unsigned amplitude = distance_i16(left, 0), other = distance_i16(right, 0);
        if (other > amplitude) amplitude = other;
        if (amplitude > peak) peak = amplitude;
        clips += (left == INT16_MAX || left == INT16_MIN) + (right == INT16_MAX || right == INT16_MIN);
        if (previous_pcm.valid) {
            unsigned step = distance_i16(left, previous_pcm.left);
            other = distance_i16(right, previous_pcm.right);
            if (other > step) step = other;
            if (i == 0) {
                edge_peak = step;
                edge_steps += step >= 12000;
            } else {
                inner_steps += step >= 12000;
            }
        }
        previous_pcm.left = left;
        previous_pcm.right = right;
        previous_pcm.valid = 1;
    }
    update_peak(&pcm_peak, peak);
    update_peak(&pcm_edge_peak, edge_peak);
    atomic_fetch_add_explicit(&pcm_frames, count, memory_order_relaxed);
    atomic_fetch_add_explicit(&pcm_clips, clips, memory_order_relaxed);
    atomic_fetch_add_explicit(&pcm_edge_steps, edge_steps, memory_order_relaxed);
    atomic_fetch_add_explicit(&pcm_inner_steps, inner_steps, memory_order_relaxed);
}

static void report_pcm(void)
{
    ios_trace("[DSaudio-pcm] frames=%llu peak=%u fullScale=%llu boundaryPeak=%u boundarySteps=%llu innerSteps=%llu",
        (unsigned long long)atomic_exchange(&pcm_frames,0),atomic_exchange(&pcm_peak,0),
        (unsigned long long)atomic_exchange(&pcm_clips,0),atomic_exchange(&pcm_edge_peak,0),
        (unsigned long long)atomic_exchange(&pcm_edge_steps,0),(unsigned long long)atomic_exchange(&pcm_inner_steps,0));
    if (output && timeline) {
        AudioTimeStamp point = {0};
        Boolean discontinuity = 0;
        OSStatus err = AudioQueueGetCurrentTime(output, timeline, &point, &discontinuity);
        ios_trace("[DSaudio-clock] sample=%.0f valid=%d discontinuity=%d error=%d",
            point.mSampleTime,(point.mFlags & kAudioTimeStampSampleTimeValid)!=0,discontinuity,(int)err);
    }
}
