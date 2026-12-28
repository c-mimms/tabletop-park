// What a park has: census HOME PARK
// Prints one line for each thing: state, kind, identifier, times placed, name. State is open, research or placed.
// For scenery there is one more: how many of those placed change their picture as the viewer walks round.
#include "platform.h"
#include "scene.h"

#include <algorithm>
#include <cstdio>
#include <map>
#include <openrct2/Context.h>
#include <openrct2/GameState.h>
#include <openrct2/OpenRCT2.h>
#include <openrct2/PlatformEnvironment.h>
#include <openrct2/object/Object.h>
#include <openrct2/object/ObjectManager.h>
#include <openrct2/object/SceneryGroupObject.h>
#include <openrct2/ride/Ride.h>
#include <openrct2/ride/RideData.h>
#include <openrct2/ride/RideManager.hpp>
#include <openrct2/interface/Viewport.h>
#include <openrct2/world/Map.h>
#include <openrct2/world/tile_element/BannerElement.h>
#include <openrct2/world/tile_element/LargeSceneryElement.h>
#include <openrct2/world/tile_element/PathElement.h>
#include <openrct2/world/tile_element/SmallSceneryElement.h>
#include <openrct2/world/tile_element/WallElement.h>
#include <string>

using namespace OpenRCT2;

int main(int count, char** words)
{
    if (count != 3)
        return fprintf(stderr, "census HOME PARK\n"), 2;
    gHome = words[1];
    gOpenRCT2Headless = true;
    useDiscs();
    auto context = CreateContext();
    if (!startEngine(*context) || !context->LoadParkFromFile(words[2]))
        return fprintf(stderr, "cannot load\n"), 1;
    auto& game = getGameState();
    auto& objects = context->GetObjectManager();

    std::map<const Object*, int> placed, switching;
    auto switches = [scene = Scene()](int x, int y, ViewportInteractionItem what) mutable {
        scene.clear();
        for (int rotation = 0; rotation < 4; rotation++)
            addTile(scene, x, y, rotation);
        return std::ranges::any_of(scene.faces, [&](const Face& f) { return f.what == uint8_t(what) && !f.always && !f.turns; });
    };
    for (int y = 0; y < game.mapSize.y; y++)
        for (int x = 0; x < game.mapSize.x; x++)
        {
            auto* e = MapGetFirstElementAt(TileCoordsXY{ x, y });
            if (e == nullptr)
                continue;
            do
            {
                ObjectType type;
                ObjectEntryIndex index;
                auto what = ViewportInteractionItem::scenery;
                if (auto* s = e->asSmallScenery())
                    type = ObjectType::smallScenery, index = s->getEntryIndex();
                else if (auto* l = e->asLargeScenery(); l != nullptr && l->getSequenceIndex() == 0)
                    type = ObjectType::largeScenery, index = l->getEntryIndex(), what = ViewportInteractionItem::largeScenery;
                else if (auto* w = e->asWall())
                    type = ObjectType::walls, index = w->getEntryIndex(), what = ViewportInteractionItem::wall;
                else if (auto* p = e->asPath(); p != nullptr && p->hasAddition())
                    type = ObjectType::pathAdditions, index = p->getAdditionEntryIndex(), what = ViewportInteractionItem::pathAddition;
                else
                    continue;
                auto* object = objects.GetLoadedObject(type, index);
                placed[object]++;
                switching[object] += switches(x, y, what);
            } while (!(e++)->isLastForTile());
        }
    std::map<std::pair<int, int>, int> built;
    for (auto& ride : RideManager(game))
        built[{ ride.type, ride.subtype }]++;

    auto show = [&](const char* state, const char* kind, const Object* o, int times) {
        if (o != nullptr)
            printf("%s\t%s\t%s\t%d\t%s\t%d\n", state, kind, std::string(o->GetIdentifier()).c_str(), times, o->GetName().c_str(), switching[o]);
    };
    auto list = [&](const char* state, const std::vector<ResearchItem>& items) {
        for (auto& i : items)
        {
            if (i.type == Research::EntryType::ride)
            {
                auto* o = objects.GetLoadedObject(ObjectType::ride, i.entryIndex);
                auto* entry = GetRideEntryByIndex(i.entryIndex);
                int type = i.baseRideType != kRideTypeNull ? i.baseRideType : entry != nullptr ? entry->GetFirstNonNullRideType() : 0;
                auto it = built.find({ type, i.entryIndex });
                show(state, std::string("ride:").append(GetRideTypeDescriptor(type).Name).c_str(), o, it == built.end() ? 0 : it->second);
                if (it != built.end())
                    built.erase(it);
            }
            else if (auto* group = objects.GetLoadedObject<SceneryGroupObject>(i.entryIndex))
                for (auto& item : group->GetItems())
                {
                    auto* o = objects.GetLoadedObject(item);
                    if (o != nullptr)
                        show(state, std::string("scenery:").append(group->GetIdentifier()).c_str(), o, placed[o]), placed.erase(o);
                }
        }
    };
    list("open", game.researchItemsInvented);
    list("research", game.researchItemsUninvented);
    for (auto& [key, times] : built)
        show("placed", std::string("ride:").append(GetRideTypeDescriptor(key.first).Name).c_str(),
             objects.GetLoadedObject(ObjectType::ride, key.second), times);
    for (auto& [o, times] : placed)
        show("placed", "scenery:", o, times);
}
