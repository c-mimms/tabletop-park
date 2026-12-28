#include "pose.h"

#include <cmath>
#include <openrct2/ride/Vehicle.h>

using namespace OpenRCT2;

namespace
{
    using Turn = std::array<std::array<float, 3>, 3>;
    constexpr float kTrueHeight = .8164966f;

    Turn operator*(const Turn& a, const Turn& b)
    {
        Turn out{};
        for (size_t i = 0; i < 3; i++)
            for (size_t j = 0; j < 3; j++)
                for (size_t k = 0; k < 3; k++)
                    out[i][j] += a[i][k] * b[k][j];
        return out;
    }

    // Anticlockwise when the axis points at the viewer.
    Turn about(float x, float y, float z, float degrees)
    {
        float c = std::cos(degrees * float(M_PI) / 180), s = std::sin(degrees * float(M_PI) / 180), d = 1 - c;
        return { { { c + x * x * d, x * y * d - z * s, x * z * d + y * s },
                   { y * x * d + z * s, c + y * y * d, y * z * d - x * s },
                   { z * x * d - y * s, z * y * d + x * s, c + z * z * d } } };
    }

    Turn yaw(float degrees) { return about(0, 0, 1, -degrees); }
    Turn climb(float degrees) { return about(0, 1, 0, degrees); }
    Turn bankLeft(float degrees) { return about(1, 0, 0, degrees); }

    // The slopes follow from the rise and run of the track pieces.
    float climbOf(VehiclePitch pitch)
    {
        using enum VehiclePitch;
        switch (pitch)
        {
            case up8: return 8.2f;
            case up12: return 11.1f;
            case up16: return 16.1f;
            case up25: return 22.2f;
            case up42: return 40;
            case up50: return 49.1f;
            case up60: return 58.5f;
            case up75: return 75;
            case up90: return 90;
            case up105: return 105;
            case up120: return 120;
            case up135: return 135;
            case up150: return 150;
            case up165: return 165;
            case down8: return -8.2f;
            case down12: return -11.1f;
            case down16: return -16.1f;
            case down25: case uninvertingDown25: return -22.2f;
            case down42: case uninvertingDown42: return -40;
            case down50: return -49.1f;
            case down60: case uninvertingDown60: return -58.5f;
            case down75: return -75;
            case down90: return -90;
            case down105: return -105;
            case down120: return -120;
            case down135: return -135;
            case down150: return -150;
            case down165: return -165;
            case inverted: return 180;
            case upHalfHelixLarge: return 2.7f;
            case upHalfHelixSmall: return 4.5f;
            case upQuarterHelix: return 5.5f;
            case downHalfHelixLarge: return -2.7f;
            case downHalfHelixSmall: return -4.5f;
            case downQuarterHelix: return -5.5f;
            case curvedLiftHillUp: return 9.1f;
            case curvedLiftHillDown: return -9.1f;
            default: return 0;
        }
    }

    // A corkscrew turns the car over about a level axis, halfway between straight ahead and the side it goes to.
    Turn slopeOf(VehiclePitch pitch)
    {
        using enum VehiclePitch;
        constexpr float kHalf = float(M_SQRT1_2);
        auto step = [&](VehiclePitch first) { return 30.f * float(int(pitch) - int(first) + 1); };
        auto within = [&](VehiclePitch first, VehiclePitch last) { return pitch >= first && pitch <= last; };
        if (within(corkscrewUpLeft0, corkscrewUpLeft4))
            return about(-kHalf, -kHalf, 0, -step(corkscrewUpLeft0));
        if (within(corkscrewUpRight0, corkscrewUpRight4))
            return about(-kHalf, kHalf, 0, step(corkscrewUpRight0));
        // Coming down is going up backwards.
        if (within(corkscrewDownLeft0, corkscrewDownLeft4))
            return yaw(180) * about(-kHalf, kHalf, 0, step(corkscrewDownLeft0)) * yaw(180);
        if (within(corkscrewDownRight0, corkscrewDownRight4))
            return yaw(180) * about(-kHalf, -kHalf, 0, -step(corkscrewDownRight0)) * yaw(180);
        return climb(climbOf(pitch));
    }
}

float Lean::left(VehicleRoll roll) const
{
    using enum VehicleRoll;
    switch (roll)
    {
        case left22: case uninvertingLeft22: return small;
        case left45: case uninvertingLeft45: return large;
        case left67: return 67.5f;
        case left90: return 90;
        case left112: return 112.5f;
        case left135: return 135;
        case left157: return 157.5f;
        case right22: case uninvertingRight22: return -small;
        case right45: case uninvertingRight45: return -large;
        case right67: return -67.5f;
        case right90: return -90;
        case right112: return -112.5f;
        case right135: return -135;
        case right157: return -157.5f;
        default: return 0;
    }
}

std::array<float, 3> Pose::operator()(float x, float y, float z) const
{
    z *= kTrueHeight;
    float high = z - pivot * kTrueHeight;
    float c = std::cos(swing * float(M_PI) / 180), s = std::sin(swing * float(M_PI) / 180);
    if (how == Swing::turns)
    {
        float behind = x - pivot;
        x = pivot + behind * c + y * s;
        y = y * c - behind * s;
    }
    else if (how == Swing::rolls || high < 0)
    {
        z += high * (c - 1) - y * s;
        y = y * c + high * s;
    }
    auto along = [&](const std::array<float, 3>& row) { return row[0] * x + row[1] * y + row[2] * z; };
    return { along(rows[0]), along(rows[1]), along(rows[2]) / kTrueHeight };
}

Pose poseOf(const Vehicle& car, const Lean& lean)
{
    Turn heading = yaw(car.orientation * 11.25f);
    if (lean.how == Swing::upright)
        return { heading };
    Turn turn = heading * slopeOf(car.pitch) * bankLeft(lean.left(car.roll));
    if (lean.how == Swing::spins)
        return { turn * yaw(-car.orientation * 11.25f) * yaw(car.spin_sprite * 360 / 256.f) };
    if (car.flags.has(VehicleFlag::carIsReversed))
        turn = turn * yaw(180);
    int step = car.SwingSprite;
    float swing = lean.swing * float(step % 2 ? (step + 1) / 2 : -step / 2);
    return { turn, swing, lean.pivot, lean.how };
}
