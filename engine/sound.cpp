#include "sound.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <mutex>
#include <openrct2/audio/Audio.h>
#include <openrct2/audio/AudioChannel.h>
#include <openrct2/audio/AudioContext.h>
#include <openrct2/audio/AudioMixer.h>
#include <openrct2/audio/AudioSource.h>
#include <openrct2/config/Config.h>
#include <thread>
#include <vector>

using namespace OpenRCT2;
using namespace OpenRCT2::Audio;

namespace
{
    std::recursive_mutex mixing;
    std::atomic<float> loudness{ 1 };
    std::atomic<int> loudest{ 0 };

    uint32_t number(const uint8_t* from, int bytes)
    {
        uint32_t v = 0;
        for (int i = 0; i < bytes; i++)
            v |= uint32_t(from[i]) << (8 * i);
        return v;
    }

    struct Sound final : IAudioSource
    {
        std::unique_ptr<IStream> stream; // long music stays in its file
        std::vector<uint8_t> memory;
        uint64_t begin = 0, length = 0;
        int channels = 1, rate = 22050, sample = 2; // bytes in a sample
        std::atomic<bool> released{ false };

        int frame() const
        {
            return channels * sample;
        }
        void Release() override
        {
            released = true;
        }
        bool IsReleased() const override
        {
            return released;
        }
        int32_t GetBytesPerSecond() const override
        {
            return rate * frame();
        }
        uint64_t GetLength() const override
        {
            return length;
        }
        size_t Read(void* to, uint64_t offset, size_t count) override
        {
            if (offset >= length)
                return 0;
            count = size_t(std::min<uint64_t>(count, length - offset));
            if (stream == nullptr)
                return memcpy(to, memory.data() + offset, count), count;
            if (stream->GetPosition() != begin + offset)
                stream->SetPosition(begin + offset);
            return size_t(stream->TryRead(to, count));
        }

        bool format(const uint8_t* f)
        {
            channels = int(number(f + 2, 2)), rate = int(number(f + 4, 4)), sample = int(number(f + 14, 2)) / 8;
            return number(f, 2) == 1 && (channels == 1 || channels == 2) && (sample == 1 || sample == 2) && rate > 0;
        }
    };

    struct Channel final : IAudioChannel
    {
        std::shared_ptr<Sound> sound;
        std::atomic<MixerGroup> group{ MixerGroup::sound };
        std::atomic<double> rate{ 1 };
        std::atomic<uint64_t> offset{ 0 };
        std::atomic<int32_t> loop{ 0 }, volume{ kMixerVolumeMax };
        std::atomic<float> pan{ .5f };
        std::atomic<bool> stopping{ false }, done{ true }, deleteOnDone{ false };
        double between = 0; // how far past the frame at offset, 0 to 1
        float left = -1, right = -1; // as last heard

        IAudioSource* GetSource() const override { return sound.get(); }
        MixerGroup GetGroup() const override { return group; }
        void SetGroup(MixerGroup g) override { group = g; }
        double GetRate() const override { return rate; }
        void SetRate(double r) override { rate = std::max(.001, r); }
        uint64_t GetOffset() const override { return offset; }
        bool SetOffset(uint64_t to) override
        {
            std::lock_guard hold(mixing);
            if (sound == nullptr || to >= sound->length)
                return false;
            offset = to / sound->frame() * sound->frame(), between = 0;
            return true;
        }
        int32_t GetLoop() const override { return loop; }
        void SetLoop(int32_t l) override { loop = l; }
        int32_t GetVolume() const override { return volume; }
        float GetVolumeL() const override { return side(-1); }
        float GetVolumeR() const override { return side(1); }
        float GetOldVolumeL() const override { return side(-1); }
        float GetOldVolumeR() const override { return side(1); }
        int32_t GetOldVolume() const override { return volume; }
        void SetVolume(int32_t v) override { volume = std::clamp(v, 0, kMixerVolumeMax); }
        float GetPan() const override { return pan; }
        void SetPan(float p) override { pan = std::clamp(p, 0.f, 1.f); }
        bool IsStopping() const override { return stopping; }
        void SetStopping(bool s) override { stopping = s; }
        bool IsDone() const override { return done; }
        void SetDone(bool d) override { done = d; }
        bool DeleteOnDone() const override { return deleteOnDone; }
        void SetDeleteOnDone(bool d) override { deleteOnDone = d; }
        bool IsPlaying() const override { return !done; }
        void Play(IAudioSource*, int32_t l) override { loop = l, offset = 0, done = false; }
        void Stop() override { stopping = true; }
        void UpdateOldVolume() override {}

        // The game takes up to 100 decibels off the far side. So close to the ears, 12 is plenty.
        float side(int which) const
        {
            float away = (pan - .5f) * float(-which);
            return away <= 0 ? 1 : std::pow(10.f, -std::min(away * 100, 12.f) / 20);
        }

        size_t Read(void* to, size_t count) override
        {
            size_t got = 0;
            while (got < count && !done)
            {
                size_t n = sound->Read(static_cast<uint8_t*>(to) + got, offset, count - got);
                got += n, offset += n;
                if (n == 0 || offset >= sound->length)
                {
                    if (loop == kMixerLoopNone || sound->length == 0)
                        done = true;
                    else
                    {
                        if (loop != kMixerLoopInfinite)
                            loop--;
                        offset = 0;
                    }
                }
            }
            return got;
        }
    };

    struct Mixer final : IAudioMixer
    {
        std::vector<std::shared_ptr<Sound>> sounds;
        std::vector<std::shared_ptr<Channel>> playing;
        std::vector<uint8_t> raw;
        std::vector<float> sum;

        void Init(const char*) override {}
        void Close() override {}
        void Lock() override { mixing.lock(); }
        void Unlock() override { mixing.unlock(); }
        void SetVolume(float v) override { loudness = v; }

        std::shared_ptr<IAudioChannel> Play(IAudioSource* source, int32_t loop, bool deleteOnDone) override
        {
            std::lock_guard hold(mixing);
            auto found = std::find_if(sounds.begin(), sounds.end(), [&](auto& s) { return s.get() == source; });
            if (found == sounds.end())
                return nullptr;
            auto c = std::make_shared<Channel>();
            c->sound = *found, c->deleteOnDone = deleteOnDone;
            c->Play(source, loop);
            playing.push_back(c);
            return c;
        }

        IAudioSource* add(std::shared_ptr<Sound> s)
        {
            std::lock_guard hold(mixing);
            std::erase_if(sounds, [](auto& old) { return old->released && old.use_count() == 1; });
            sounds.push_back(std::move(s));
            return sounds.back().get();
        }

        // Reads what the block needs and one frame more, then steps back to where the next block starts.
        void mix(Channel& c, int frames, float level)
        {
            Sound& s = *c.sound;
            double step = c.rate * s.rate / kSoundRate;
            int need = int(c.between + step * frames) + 2, size = s.frame();
            uint64_t from = c.offset;
            int32_t loops = c.loop;
            raw.resize(size_t(need) * size);
            int got = int(c.Read(raw.data(), raw.size())) / size;
            double end = c.between + step * frames;
            if (got == need)
            {
                uint64_t next = from + uint64_t(end) * size;
                if (next >= s.length)
                    next = (next - s.length) % s.length;
                else
                    c.loop = loops;
                c.done = false, c.offset = next;
            }

            float left = level * c.side(-1), right = level * c.side(1);
            bool leaving = c.stopping || s.released;
            if (leaving)
                left = right = 0;
            if (c.left < 0)
                c.left = from > 0 ? 0 : left, c.right = from > 0 ? 0 : right;
            const float ease = 1 - std::exp(-1.f / (.012f * kSoundRate));
            auto value = [&](int frame, int channel) {
                if (frame >= got)
                    return 0.f;
                const uint8_t* p = raw.data() + frame * size + (s.channels == 2 ? channel : 0) * s.sample;
                return s.sample == 1 ? (float(*p) - 128) / 128 : float(int16_t(number(p, 2))) / 32768;
            };
            double at = c.between;
            for (int i = 0; i < frames; i++, at += step)
            {
                int f = int(at);
                float t = float(at - f);
                c.left += (left - c.left) * ease, c.right += (right - c.right) * ease;
                sum[size_t(i) * 2] += (value(f, 0) * (1 - t) + value(f + 1, 0) * t) * c.left;
                sum[size_t(i) * 2 + 1] += (value(f, 1) * (1 - t) + value(f + 1, 1) * t) * c.right;
            }
            c.between = end - std::floor(end);
            if (leaving && c.left + c.right < .001f)
                c.done = true;
        }

        void mix(int16_t* out, int frames)
        {
            std::lock_guard hold(mixing);
            sum.assign(size_t(frames) * 2, 0);
            auto& set = Config::Get().sound;
            float all = set.masterSoundEnabled ? float(set.masterVolume) / 100 * loudness / kMixerVolumeMax : 0;
            float effects = set.soundEnabled ? all * std::pow(float(set.soundVolume) / 100, 10.f / 6) : 0;
            float music = all * std::pow(float(set.rideMusicVolume) / 100, 10.f / 6);
            for (auto& c : playing)
                if (!c->done)
                    mix(*c, frames, float(c->volume) * (c->group == MixerGroup::sound ? effects : music));
            std::erase_if(playing, [](auto& c) { return c->done && (c->deleteOnDone || c->stopping || c->sound->released); });
            float peak = 0;
            for (size_t i = 0; i < sum.size(); i++)
            {
                float v = sum[i], loud = std::abs(v);
                if (loud > .7f) // bend instead of clipping
                    v = std::copysign(.7f + .3f * std::tanh((loud - .7f) / .3f), v);
                out[i] = int16_t(std::lround(v * 32767));
                peak = std::max(peak, std::abs(v));
            }
            loudest = std::max(loudest.load(), int(peak * 100));
        }
    } mixer;

    struct Output final : IAudioContext
    {
        IAudioMixer* GetMixer() override { return &mixer; }
        std::vector<std::string> GetOutputDevices() override { return {}; }
        void SetOutputDevice(const std::string&) override {}

        // A count, the place of each sound, then for each its length, its format (18 bytes) and its samples.
        IAudioSource* CreateStreamFromCSS(std::unique_ptr<IStream> from, uint32_t index) override
        {
            uint8_t head[22];
            uint64_t start = from->GetPosition();
            from->SetPosition(start + 4 + uint64_t(index) * 4);
            if (from->TryRead(head, 4) != 4)
                return nullptr;
            from->SetPosition(start + number(head, 4));
            auto s = std::make_shared<Sound>();
            if (from->TryRead(head, 22) != 22 || !s->format(head + 4))
                return nullptr;
            s->length = number(head, 4) / uint32_t(s->frame()) * uint32_t(s->frame());
            if (s->length > from->GetLength() - from->GetPosition())
                return nullptr;
            s->memory.resize(s->length);
            from->Read(s->memory.data(), s->length);
            return mixer.add(std::move(s));
        }

        IAudioSource* CreateStreamFromWAV(std::unique_ptr<IStream> from) override
        {
            uint8_t head[16];
            if (from == nullptr || from->TryRead(head, 12) != 12 || memcmp(head, "RIFF", 4) != 0 || memcmp(head + 8, "WAVE", 4) != 0)
                return nullptr;
            auto s = std::make_shared<Sound>();
            bool known = false;
            while (from->TryRead(head, 8) == 8)
            {
                uint64_t size = number(head + 4, 4), at = from->GetPosition();
                if (memcmp(head, "data", 4) == 0)
                {
                    if (!known)
                        return nullptr;
                    s->begin = at, s->length = std::min(size, from->GetLength() - at) / uint32_t(s->frame()) * uint32_t(s->frame());
                    s->stream = std::move(from);
                    return mixer.add(std::move(s));
                }
                if (memcmp(head, "fmt ", 4) == 0)
                    known = from->TryRead(head, 16) == 16 && s->format(head);
                from->SetPosition(std::min(at + size, from->GetLength()));
            }
            return nullptr;
        }

        void StartTitleMusic() override {}
        void ToggleAllSounds() override {}
        void PauseSounds() override {}
        void UnpauseSounds() override {}
        void StopAll() override {}
        void StopCrowdSound() override {}
        void StopRideMusic() override {}
        void StopTitleMusic() override {}
        void StopVehicleSounds() override {}
    };
} // namespace

std::unique_ptr<IAudioContext> createSound()
{
    return std::make_unique<Output>();
}

void soundReady()
{
    OpenRCT2::Audio::Init();
    OpenRCT2::Audio::PopulateDevices();
    OpenRCT2::Audio::InitRideSoundsAndInfo();
    OpenRCT2::Audio::gGameSoundsOff = !Config::Get().sound.masterSoundEnabled;
}

bool soundToSpeakers = true;

void soundGain(float gain)
{
    loudness = gain;
}

void soundMix(int16_t* stereo, int frames)
{
    mixer.mix(stereo, frames);
}

void soundSave(const std::string& path, const std::vector<int16_t>& stereo)
{
    uint32_t size = uint32_t(stereo.size() * 2);
    const uint32_t head[]{ 0x46464952, size + 36, 0x45564157, 0x20746d66, 16, 0x20001, kSoundRate, kSoundRate * 4, 0x100004, 0x61746164, size };
    std::ofstream wav(path, std::ios::binary);
    wav.write(reinterpret_cast<const char*>(head), sizeof head), wav.write(reinterpret_cast<const char*>(stereo.data()), size);
}

int soundLoudest()
{
    return loudest.exchange(0);
}

#ifdef __ANDROID__

#include <aaudio/AAudio.h>
#include <sys/resource.h>
#include <unistd.h>

namespace
{
    // Files are read on a thread of our own, a little ahead, so that a slow read never makes a gap.
    constexpr uint32_t kRing = 8192, kAhead = 2400, kBlock = 480;
    int16_t ring[kRing * 2];
    std::atomic<uint32_t> written{ 0 }, taken{ 0 };
    std::atomic<int> gaps{ 0 };
    std::atomic<bool> wanted{ false }, lost{ false };

    aaudio_data_callback_result_t speakers(AAudioStream*, void*, void* data, int32_t frames)
    {
        auto* out = static_cast<int16_t*>(data);
        uint32_t from = taken, have = std::min(written - from, uint32_t(frames));
        for (uint32_t i = 0; i < have; i++)
            memcpy(out + i * 2, ring + ((from + i) % kRing) * 2, 4);
        memset(out + have * 2, 0, size_t(uint32_t(frames) - have) * 4);
        taken = from + have;
        gaps += have < uint32_t(frames) && wanted;
        return AAUDIO_CALLBACK_RESULT_CONTINUE;
    }

    AAudioStream* openSpeakers()
    {
        AAudioStreamBuilder* b = nullptr;
        AAudioStream* s = nullptr;
        if (AAudio_createStreamBuilder(&b) != AAUDIO_OK)
            return nullptr;
        AAudioStreamBuilder_setSampleRate(b, kSoundRate);
        AAudioStreamBuilder_setChannelCount(b, 2);
        AAudioStreamBuilder_setFormat(b, AAUDIO_FORMAT_PCM_I16);
        AAudioStreamBuilder_setPerformanceMode(b, AAUDIO_PERFORMANCE_MODE_LOW_LATENCY);
        AAudioStreamBuilder_setUsage(b, AAUDIO_USAGE_GAME);
        AAudioStreamBuilder_setDataCallback(b, speakers, nullptr);
        AAudioStreamBuilder_setErrorCallback(b, [](AAudioStream*, void*, aaudio_result_t) { lost = true; }, nullptr);
        aaudio_result_t result = AAudioStreamBuilder_openStream(b, &s);
        AAudioStreamBuilder_delete(b);
        printf("speakers: %s\n", AAudio_convertResultToText(result));
        return result == AAUDIO_OK ? s : nullptr;
    }

    void feed()
    {
        setpriority(PRIO_PROCESS, id_t(gettid()), -16);
        AAudioStream* stream = nullptr;
        bool going = false;
        for (;;)
        {
            if (lost.exchange(false) && stream != nullptr)
                AAudioStream_close(stream), stream = nullptr, going = false;
            if (!wanted)
            {
                if (going)
                    AAudioStream_requestPause(stream), going = false;
                std::this_thread::sleep_for(std::chrono::milliseconds(20));
                continue;
            }
            while (written - taken < kAhead)
                mixer.mix(ring + (written % kRing) * 2, int(std::min(kBlock, kRing - written % kRing))),
                    written += std::min(kBlock, kRing - written % kRing);
            if (stream == nullptr && (stream = openSpeakers()) == nullptr)
                std::this_thread::sleep_for(std::chrono::seconds(1));
            if (stream != nullptr && !going)
                AAudioStream_requestStart(stream), going = true;
            std::this_thread::sleep_for(std::chrono::milliseconds(5));
        }
    }
}

void soundPlay(bool on)
{
    static bool started = false;
    wanted = on && soundToSpeakers;
    if (wanted && !started)
        started = true, std::thread(feed).detach();
}

int soundGaps()
{
    return gaps.exchange(0);
}

#else

void soundPlay(bool)
{
}

int soundGaps()
{
    return 0;
}

#endif
