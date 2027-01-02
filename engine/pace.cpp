// Runs the headset's game thread on the Mac and takes its updates as the app would, to measure it:
//   pace HOME PARK SECONDS [TILE_X TILE_Y [VIEW_FLAGS]]
// With a tile, a made-up laser points there and sways over its neighbours. With VIEW_FLAGS, the view changes halfway.
#include "../quest/park.h"
#include "scene.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <openrct2/interface/Viewport.h>
#include <openrct2/interface/Window.h>
#include <openrct2/interface/WindowBase.h>

static double now()
{
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

int main(int count, char** words)
{
    if (count < 4)
        return printf("pace HOME PARK SECONDS [TILE_X TILE_Y [VIEW_FLAGS]]\n"), 1;
    LivePark park;
    double seconds = atof(words[3]);
    bool points = count > 5;
    float x = points ? float(atof(words[4]) * 32) : 2000, y = points ? float(atof(words[5]) * 32) : 2000;
    park.eyeX = x + 6000, park.eyeY = y + 5000;
    park.start(words[1], words[2], {});
    Update u;
    double begin = now();
    while (!park.ready && park.problem().empty())
        while (park.take(u))
            ;
    printf("built in %.2f s %s\n", now() - begin, park.problem().c_str());
    park.running = true;
    park.timing();
    begin = now();
    double asked = 0;
    int kept = 0;
    for (int frame = 0; now() - begin < seconds; frame++)
    {
        double next = begin + frame / 72.;
        if (points)
        {
            Pointer p;
            p.over = Pointer::park;
            float to[3] = { x + 64 * std::sin(frame / 50.f), y, park.ground + 100 }, from[3] = { x + 1500, y + 1500, park.ground + 1500 };
            float length = std::hypot(to[0] - from[0], to[1] - from[1], to[2] - from[2]);
            for (int i = 0; i < 3; i++)
                p.origin[i] = from[i], p.direction[i] = (to[i] - from[i]) / length;
            park.point(p);
        }
        if (count > 6 && !asked && now() - begin > seconds / 2)
            asked = now(), OpenRCT2::WindowGetMain()->viewport->flags.holder = uint32_t(strtoul(words[6], nullptr, 0));
        double end = now() + .003;
        while (now() < end && park.take(u))
            if (u.together)
                kept++;
            else if (u.kind == Update::showTogether)
                printf("the new view came after %.2f s, %d pieces at once\n", now() - asked, kept);
        while (now() < next)
            std::this_thread::sleep_for(std::chrono::microseconds(200));
    }
    auto t = park.timing();
    printf("%d ticks, %d late, tick %.2f, windows %.2f, moving %.2f, fixed %.2f, slowest %.1f ms, %.1f chunks a tick, %d pages\n", t.ticks, t.late, t.tick, t.game,
           t.moving, t.fixed, t.slowest, double(t.chunksSent) / t.ticks, t.layers);
    park.stop();
}
