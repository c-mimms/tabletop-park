// Load a park and time the game: bench HOME PARK TICKS
#include "platform.h"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <openrct2/Context.h>
#include <openrct2/GameState.h>
#include <openrct2/OpenRCT2.h>
#include <openrct2/PlatformEnvironment.h>
#include <openrct2/entity/EntityList.h>
#include <openrct2/entity/Guest.h>
#include <openrct2/entity/Staff.h>
#include <openrct2/ride/Ride.h>
#include <openrct2/ride/RideManager.hpp>
#include <openrct2/ride/Vehicle.h>
#include <vector>

using namespace OpenRCT2;

static double now()
{
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

int main(int argc, char** argv)
{
    if (argc != 4)
        return fprintf(stderr, "bench HOME PARK TICKS\n"), 2;
    gHome = argv[1];
    gOpenRCT2Headless = true;
    gOpenRCT2NoGraphics = true;
    double start = now();
    auto context = CreateContext();
    context->GetPlatformEnvironment().SetBasePath(DirBase::rct2, gHome + "/rct2");
    if (!context->Initialise())
        return fprintf(stderr, "engine did not start\n"), 1;
    double ready = now();
    if (!context->LoadParkFromFile(argv[2]))
        return fprintf(stderr, "park did not load\n"), 1;
    double loaded = now();
    std::vector<double> ticks(static_cast<size_t>(atoi(argv[3])));
    for (auto& t : ticks)
    {
        double begin = now();
        gameStateUpdateLogic();
        t = now() - begin;
    }
    auto& state = getGameState();
    int rides = 0;
    for ([[maybe_unused]] auto& ride : RideManager(state))
        rides++;
    double total = 0;
    for (auto t : ticks)
        total += t;
    std::sort(ticks.begin(), ticks.end());
    printf(
        "start %.0f ms, load %.0f ms, %zu ticks: mean %.3f ms, median %.3f, 99%% %.3f, worst %.3f\n", ready - start,
        loaded - ready, ticks.size(), total / ticks.size(), ticks[ticks.size() / 2], ticks[ticks.size() * 99 / 100], ticks.back());
    printf(
        "rides %d, guests %d, staff %d, vehicles %d\n", rides, state.entities.getEntityListCount(EntityType::guest),
        state.entities.getEntityListCount(EntityType::staff), state.entities.getEntityListCount(EntityType::vehicle));
}
