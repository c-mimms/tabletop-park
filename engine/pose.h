// How a ride car stands on its track.
#pragma once

#include <optional>
#include <array>
#include <openrct2/ride/Angles.h>

namespace OpenRCT2
{
    struct Vehicle;
}

enum class Swing : uint8_t
{
    rolls, // about a level line along the car, pivot high
    hangs, // the same, but what is above that line stays with the track
    turns, // about an upright line, pivot behind the car's middle
    spins, // all the way round, whichever way the track goes
    upright, // not at all, and it stays level on slopes
};
struct Pose
{
    static constexpr float kHeight = .8164966f; // how much of the game's height is true

    std::array<std::array<float, 3>, 3> rows; // in true lengths
    float swing = 0;                          // degrees, see Lean
    float pivot = 0;
    Swing how = Swing::rolls;

    // From the car's own space, where its front is at -x, to the park's directions. Heights are the game's.
    std::array<float, 3> operator()(float x, float y, float z) const
    {
        if (swing != 0)
        {
            auto at = swung(x, y, z);
            x = at[0], y = at[1], z = at[2];
        }
        z *= kHeight;
        auto along = [&](const std::array<float, 3>& row) { return row[0] * x + row[1] * y + row[2] * z; };
        return { along(rows[0]), along(rows[1]), along(rows[2]) / kHeight };
    }

private:
    std::array<float, 3> swung(float x, float y, float z) const;
};
// How far the pictures of a ride really lean, in degrees, where the game says 22 and where it says 45. The first wooden
// coasters lean less than the rest, and so do their cars.
struct Lean
{
    float small = 22.5f, large = 45;
    std::optional<float> centre; // how high over the base of the track a bank turns, else where the train is
    // Cars that swing go out to the left on odd steps and to the right on even ones, so many degrees for each.
    float swing = 0, pivot = 0;
    Swing how = Swing::rolls;
    float left(VehicleRoll roll) const;
};
Pose poseOf(const OpenRCT2::Vehicle& car, const Lean& lean);
