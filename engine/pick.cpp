#include "pick.h"

#include "scene.h"

#include <algorithm>
#include <cmath>
#include <unordered_set>

ParkHit pickPark(const Pointer& p, Block b, const std::function<int(int, int)>& rotationOf, Reach reach)
{
    ParkHit hit;
    const float *o = p.origin, *d = p.direction;
    constexpr float kHighest = 2100, kMargin = 1.5f * 32;
    const float low[3]{ b.x0 * 32 - kMargin, b.y0 * 32 - kMargin, 0 };
    const float high[3]{ b.x1 * 32 + kMargin, b.y1 * 32 + kMargin, kHighest };
    float from = 0, to = 1e9f;
    for (int i = 0; i < 3; i++)
    {
        if (std::abs(d[i]) < 1e-7f)
        {
            if (o[i] < low[i] || o[i] > high[i])
                return hit;
            continue;
        }
        float a = (low[i] - o[i]) / d[i], z = (high[i] - o[i]) / d[i];
        from = std::max(from, std::min(a, z)), to = std::min(to, std::max(a, z));
    }
    if (from >= to)
        return hit;

    float across = std::hypot(d[0], d[1]), step = across > 1e-7f ? 16 / across : to - from;
    std::unordered_set<int> seen;
    for (float t = from; t <= to + step; t += step)
    {
        if (hit.found && t > hit.distance + 4 * step)
            break;
        int middleX = int(std::floor((o[0] + d[0] * t) / 32)), middleY = int(std::floor((o[1] + d[1] * t) / 32));
        for (int y = std::max(middleY - 1, b.y0); y <= std::min(middleY + 1, b.y1 - 1); y++)
            for (int x = std::max(middleX - 1, b.x0); x <= std::min(middleX + 1, b.x1 - 1); x++)
            {
                if (!seen.insert(y * 1024 + x).second)
                    continue;
                int rotation = rotationOf(x, y);
                uint8_t what = 0;
                float at = meetTile(o, d, p.eye, x, y, rotation, reach, what);
                if (at > 0 && (!hit.found || at < hit.distance))
                    hit = { true, o[0] + d[0] * at, o[1] + d[1] * at, o[2] + d[2] * at, x, y, rotation, what, at };
            }
    }
    return hit;
}
