#pragma once
// The game's sound effects and ride music, mixed here in place of OpenRCT2's own SDL version.

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace OpenRCT2::Audio
{
    struct IAudioContext;
}

constexpr int kSoundRate = 48000;

std::unique_ptr<OpenRCT2::Audio::IAudioContext> createSound();
void soundReady(); // once a park is loaded and the engine may be heard
void soundGain(float gain);

// For tests, which take the sound themselves instead of sending it to the speakers.
extern bool soundToSpeakers;
void soundMix(int16_t* stereo, int frames);
void soundSave(const std::string& wav, const std::vector<int16_t>& stereo);

// The headset's speakers. Without them, on the Mac, these do nothing.
void soundPlay(bool on);
int soundLoudest(); // percent of full scale, since the last call
int soundGaps(); // times that the speakers ran dry since the last call
