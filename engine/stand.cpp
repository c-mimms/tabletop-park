// Stand one ride, shop, piece of scenery, station style or park entrance on an empty lawn and write down every sprite the game draws for it:
//   stand HOME OBJECT OUT_FOLDER [TICKS]
// Writes sprites.json and sprites.bin for the shape tools, and lawn.park, with riders on board, to look at.
#include "platform.h"
#include "scene.h"
#include "shapes.h"

#include <array>
#include <bit>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <map>
#include <openrct2/Context.h>
#include <openrct2/Game.h>
#include <openrct2/GameState.h>
#include <openrct2/OpenRCT2.h>
#include <openrct2/PlatformEnvironment.h>
#include <openrct2/actions/GameActionResult.h>
#include <openrct2/actions/GameActionRunner.h>
#include <openrct2/actions/park/ParkEntrancePlaceAction.h>
#include <openrct2/actions/ride/MazePlaceTrackAction.h>
#include <openrct2/actions/ride/RideCreateAction.h>
#include <openrct2/actions/ride/RideEntranceExitPlaceAction.h>
#include <openrct2/actions/ride/RideSetStatusAction.h>
#include <openrct2/actions/scenery/LargeSceneryPlaceAction.h>
#include <openrct2/actions/scenery/SmallSceneryPlaceAction.h>
#include <openrct2/actions/track/TrackPlaceAction.h>
#include <openrct2/drawing/Drawing.Sprite.h>
#include <openrct2/drawing/Drawing.h>
#include <openrct2/drawing/G1Element.h>
#include <openrct2/drawing/Palette.h>
#include <openrct2/drawing/RenderTarget.h>
#include <openrct2/entity/EntityRegistry.h>
#include <openrct2/interface/Viewport.h>
#include <openrct2/object/Object.h>
#include <openrct2/object/ObjectManager.h>
#include <openrct2/object/StationObject.h>
#include <openrct2/paint/Paint.Entity.h>
#include <openrct2/paint/tile_element/Paint.TileElement.h>
#include <openrct2/park/ParkFile.h>
#include <openrct2/ride/Ride.h>
#include <openrct2/ride/RideData.h>
#include <openrct2/ride/RideEntry.h>
#include <openrct2/ride/Vehicle.h>
#include <openrct2/world/Map.h>
#include <openrct2/world/tile_element/SurfaceElement.h>
#include <openrct2/world/tile_element/TrackElement.h>
#include <set>
#include <string>

using namespace OpenRCT2;
using namespace OpenRCT2::Drawing;
using namespace OpenRCT2::GameActions;

constexpr int kSide = 40, kMiddle = 20;

template<typename A>
static Result act(A action, bool free = true)
{
    action.SetFlags({ CommandFlag::apply, CommandFlag::allowDuringPaused });
    if (free)
        action.SetFlags(action.GetFlags().with(CommandFlag::noSpend));
    return GameActions::Execute(&action, getGameState());
}

template<typename R>
static bool worked(const char* what, const R& result)
{
    if (result.error != Status::ok)
        fprintf(stderr, "%s: %s\n", what, result.getErrorMessage().c_str());
    return result.error == Status::ok;
}

struct Drawn
{
    std::string name;
    uint32_t image;
    int x, y, sequence;
    uint32_t colours;
    int box[6];
    auto operator<=>(const Drawn&) const = default;
};

static std::vector<Drawn> drawn(const Object* object, int rotation, std::map<std::string, uint32_t>& images, std::map<uint32_t, ImageId>& colours, int& direction)
{
    std::vector<Drawn> out;
    RenderTarget everywhere;
    everywhere.x = everywhere.y = everywhere.cullingX = everywhere.cullingY = -(1 << 20);
    everywhere.width = everywhere.height = everywhere.cullingWidth = everywhere.cullingHeight = 1 << 21;
    for (int y = kMiddle - 8; y < kMiddle + 8; y++)
        for (int x = kMiddle - 8; x < kMiddle + 8; x++)
        {
            auto* session = PaintSessionAlloc(everywhere, { ViewportFlag::transparentBackground }, uint8_t(rotation));
            TileElementPaintSetup(*session, { x * 32, y * 32 });
            EntityPaintSetup(*session, { x * 32, y * 32 });
            for (uint32_t q = session->QuadrantBackIndex; session->QuadrantBackIndex != UINT32_MAX && q <= session->QuadrantFrontIndex; q++)
                for (auto* head = session->Quadrants[q]; head != nullptr; head = head->NextQuadrantEntry)
                    for (auto* ps = head; ps != nullptr; ps = ps->Children)
                    {
                        auto stance = stanceOf(*ps, rotation);
                        if (stance.object == nullptr || stance.object != object)
                            continue;
                        direction = stance.direction;
                        CoordsXY origin = CoordsXY{ stance.x, stance.y };
                        int across[4] = { origin.y - origin.x, -origin.x - origin.y, origin.x - origin.y, origin.x + origin.y };
                        int down[4] = { origin.x + origin.y, origin.y - origin.x, -origin.x - origin.y, origin.x - origin.y };
                        auto add = [&](ImageId image, ScreenCoordsXY at) {
                            auto name = pictureName(stance, image.GetIndex());
                            images[name] = image.GetIndex();
                            uint32_t template_ = std::bit_cast<std::array<uint32_t, 2>>(image)[1];
                            colours[template_] = image;
                            auto& b = ps->Bounds;
                            out.push_back({ name, image.GetIndex(), at.x - across[rotation], at.y - (down[rotation] / 2 - stance.z),
                                            stance.sequence, template_,
                                            { b.x - stance.x, b.y - stance.y, b.z - stance.z, b.x_end - stance.x, b.y_end - stance.y,
                                              b.z_end - stance.z } });
                        };
                        add(ps->image_id, ps->ScreenPos);
                        if (ps->Children == nullptr)
                            for (auto* extra = ps->Attached; extra != nullptr; extra = extra->NextEntry)
                                if (!extra->IsMasked)
                                    add(extra->image_id, ps->ScreenPos + extra->RelativePos);
                    }
            PaintSessionFree(session);
        }
    return out;
}

// The roof over one tile of platform, as TrackPaintUtilDrawStationCovers2 paints it.
static std::vector<Drawn> cover(const StationObject& style, int rotation, int direction, int tick, std::map<std::string, uint32_t>& images, std::map<uint32_t, ImageId>& colours)
{
    std::vector<Drawn> out;
    Stance stance;
    stance.object = &style;
    int tall = (tick - 2) / 2, open = tick % 2, turned = (rotation + direction) % 2;
    int low = tall ? 30 : 22;
    for (int part : { open ? 0 : 1, 2 })
        for (uint32_t first : { style.shelterIndex, style.shelterGlassIndex })
        {
            if (first == kImageIndexUndefined)
                continue;
            ImageId image(first + uint32_t(tall * 6 + turned * 3 + part));
            if (first == style.shelterGlassIndex)
                image = image.WithTransparency(Colour::brightRed);
            else
            {
                if (style.Flags.has(StationObjectFlag::hasPrimaryColour))
                    image = image.WithPrimary(Colour::brightRed);
                if (style.Flags.has(StationObjectFlag::hasSecondaryColour))
                    image = image.WithSecondary(Colour::yellow);
            }
            auto name = pictureName(stance, image.GetIndex());
            uint32_t template_ = std::bit_cast<std::array<uint32_t, 2>>(image)[1];
            images[name] = image.GetIndex();
            colours[template_] = image;
            out.push_back({ name, image.GetIndex(), 0, -16, kCoverSequence + tall, template_, { -16, -16, part == 2 ? low : 1, 16, 16, low } });
        }
    return out;
}

int main(int count, char** words)
{
    if (count < 4)
        return fprintf(stderr, "stand HOME OBJECT OUT_FOLDER [TICKS]\n"), 2;
    gHome = words[1];
    std::string out = words[3];
    int ticks = count > 4 ? atoi(words[4]) : 0;
    gOpenRCT2Headless = true;
    useDiscs();
    auto context = CreateContext();
    if (!startEngine(*context) || !context->LoadParkFromFile(gHome + "/rct1/Scenarios/sc0.sc4"))
        return fprintf(stderr, "engine did not start\n"), 1;
    gLegacyScene = LegacyScene::playing;
    auto& game = getGameState();
    game.cheats.sandboxMode = game.cheats.disableClearanceChecks = game.cheats.ignoreResearchStatus = true;
    game.cheats.disableAllBreakdowns = game.cheats.buildInPauseMode = true;
    MapInit({ kSide, kSide }, Colour::black);
    for (int y = 1; y < kSide - 1; y++)
        for (int x = 1; x < kSide - 1; x++)
            MapGetSurfaceElementAt(TileCoordsXY{ x, y })->setOwnership({ OwnershipFlag::landOwned });

    auto& objects = context->GetObjectManager();
    auto* object = objects.LoadObject(words[2]);
    if (object == nullptr)
        return fprintf(stderr, "no object %s\n", words[2]), 1;
    auto entry = objects.GetLoadedObjectEntryIndex(object);
    int height = MapGetSurfaceElementAt(TileCoordsXY{ kMiddle, kMiddle })->getBaseZ();
    CoordsXYZD at{ kMiddle * 32, kMiddle * 32, height, 0 };
    Ride* ride = nullptr;
    Vehicle* car = nullptr;
    bool isStation = object->GetObjectType() == ObjectType::station;
    if (isStation || object->GetObjectType() == ObjectType::ride)
    {
        if (isStation)
        {
            auto* host = objects.LoadObject("rct2.ride.hhbuild");
            if (host == nullptr)
                return fprintf(stderr, "no ride to stand the huts at\n"), 1;
            entry = objects.GetLoadedObjectEntryIndex(host);
        }
        auto type = GetRideEntryByIndex(entry)->GetFirstNonNullRideType();
        auto made = act(RideCreateAction(type, entry, 0, 0, 0, RideInspection::never));
        if (!worked("create", made))
            return 1;
        auto id = made.getData<RideId>();
        ride = GetRide(id);
        if (isStation)
            ride->entranceStyle = objects.GetLoadedObjectEntryIndex(object);
        // Paid for, as a player's are: the game notes a ride's place in another way for one that is free.
        if (!worked("place", act(TrackPlaceAction(id, ride->getRideTypeDescriptor().StartTrackPiece, type, at, 0, 0, 0, {}, false), false)))
            return 1;
        GameActions::ProcessQueue(game);
        if (type == RIDE_TYPE_MAZE)
        {
            MapGetTrackElementAt(CoordsXYZ{ at.x, at.y, height })->setMazeEntry(0xFFFF);
            // Some more tiles with paths through them, to look at.
            constexpr uint16_t kPaths[] = { 0x0232, 0x2203, 0x7022, 0x2720, 0x0772, 0x3022, 0x8A23, 0x2222 };
            for (int i = 0; i < 8; i++)
                worked("maze", act(MazePlaceTrackAction({ at.x + (i + 1) % 3 * 32, at.y + (i + 1) / 3 * 32, height }, id, kPaths[i])));
        }
        if (isTower(*ride))
            for (int i = 0; i < 4; i++)
                worked("tower", act(TrackPlaceAction(
                                    id, TrackElemType::towerSection, type, { at.x, at.y, height + 96 + i * 32, 0 }, 0, 0, 0, {}, false)));
        if (ticks > 0 || isStation)
        {
            int doors = 0;
            for (int i = 0; i < 81 * 4 && doors < 2; i++)
            {
                CoordsXY door{ (kMiddle + i / 4 % 9 - 4) * 32, (kMiddle + i / 36 - 4) * 32 };
                if (MapGetTrackElementAt(CoordsXYZ{ door, height }) != nullptr)
                    continue;
                CoordsXY inside = door + CoordsDirectionDelta[DirectionReverse(uint8_t(i & 3))];
                if (MapGetTrackElementAt(CoordsXYZ{ inside, height }) == nullptr)
                    continue;
                doors += act(RideEntranceExitPlaceAction(door, DirectionReverse(uint8_t(i & 3)), id, StationIndex::FromUnderlying(0), doors == 1))
                             .error
                    == Status::ok;
                if (doors == 1)
                    i |= 3;
            }
            if (!worked("test", act(RideSetStatusAction(id, RideStatus::testing))))
                fprintf(stderr, "%d doors\n", doors);
        }
    }
    else if (object->GetObjectType() == ObjectType::smallScenery)
        worked("place", act(SmallSceneryPlaceAction(at, 0, entry, Colour::brightRed, Colour::yellow, Colour::lightBlue)));
    else if (object->GetObjectType() == ObjectType::largeScenery)
        worked("place", act(LargeSceneryPlaceAction(at, entry, Colour::brightRed, Colour::yellow, Colour::lightBlue)));
    else if (object->GetObjectType() == ObjectType::parkEntrance)
        worked("place", act(ParkEntrancePlaceAction(at, 0, entry, false)));
    else
        return fprintf(stderr, "not a ride, scenery, station or park entrance\n"), 1;

    if (isStation)
    {
        // Only the huts stay, so that nothing hides them.
        for (int y = kMiddle - 4; y <= kMiddle + 4; y++)
            for (int x = kMiddle - 4; x <= kMiddle + 4; x++)
                while (auto* track = MapGetTrackElementAt(CoordsXYZ{ x * 32, y * 32, height }))
                    TileElementRemove(reinterpret_cast<TileElement*>(track));
        ticks = 5; // the entrance, the exit, a low platform roof with a fence and without one, and a tall one
    }
    std::filesystem::create_directories(out);
    std::map<std::string, uint32_t> images;
    std::map<uint32_t, ImageId> colours;
    std::set<std::vector<Drawn>> known;
    auto* f = fopen((out + "/sprites.json").c_str(), "w");
    int frames = 0, direction = 0;
    fprintf(f, "{\"object\": \"%s\", \"name\": \"%s\", \"frames\": [", words[2], object->GetName().c_str());
    for (int tick = 0; tick <= ticks; tick++)
    {
        if (ride != nullptr && ride->vehicles[0] != EntityId::GetNull())
            car = game.entities.getEntity<Vehicle>(ride->vehicles[0]);
        // Some rides look at the guests themselves and not at how many there are.
        std::vector<Guest*> guests;
        for (int v = 0; ride != nullptr && v < 4; v++)
        {
            auto* seats = game.entities.getEntity<Vehicle>(ride->vehicles[v]);
            if (seats == nullptr)
                continue;
            seats->num_peeps = seats->num_seats & 0x7F;
            for (int i = 0; i < 32; i++)
            {
                seats->peep_tshirt_colours[i] = Colour(6 + i % 24);
                if (i >= seats->num_peeps)
                    continue;
                auto* guest = game.entities.createEntity<Guest>();
                guest->state = PeepState::onRide;
                guest->rideSubState = PeepRideSubState::onRide;
                guest->tShirtColour = Colour(6 + i % 24);
                guest->trousersColour = Colour(7 + i % 24);
                seats->peep[i] = guest->id;
                guests.push_back(guest);
            }
        }
        if (ride != nullptr && ride->type == RIDE_TYPE_SPIRAL_SLIDE)
        {
            ride->slideInUse = 1;
            ride->spiralSlideProgress = uint8_t(1 + tick % 46);
            ride->slidePeepTShirtColour = Colour::brightRed;
        }
        if (ride != nullptr && ride->type == RIDE_TYPE_MAZE)
            ride->trackColours[0].supports = Colour(tick % 4);
        std::vector<Drawn> views[4];
        for (int r = 0; r < 4; r++)
        {
            views[r] = isStation && tick > 1 ? cover(*static_cast<const StationObject*>(object), r, direction, tick, images, colours)
                                             : drawn(object, r, images, colours, direction);
            if (isStation && tick < 2)
                std::erase_if(views[r], [&](const Drawn& d) { return d.sequence != tick; });
        }
        bool crashed = ride != nullptr && ride->flags.has(RideFlag::crashed);
        if (!crashed && (tick == ticks || (tick % 250 == 0 && ride != nullptr && isTower(*ride))))
            ParkFileExporter().Export(game, out + "/lawn.park", 3);
        for (int v = 0; ride != nullptr && v < 4; v++)
            if (auto* seats = game.entities.getEntity<Vehicle>(ride->vehicles[v]))
            {
                seats->num_peeps = 0;
                std::fill(std::begin(seats->peep), std::end(seats->peep), EntityId::GetNull());
            }
        for (auto* guest : guests)
            game.entities.entityRemove(guest);
        if (known.insert(views[0]).second)
        {
            fprintf(f, "%s{\"tick\": %d, \"frame\": %d, \"views\": [", frames++ ? ",\n" : "\n", tick, car == nullptr ? 0 : car->flatRideAnimationFrame);
            for (int r = 0; r < 4; r++)
            {
                fprintf(f, "%s[", r ? ", " : "");
                for (auto& d : views[r])
                    fprintf(f, "%s[\"%s\", %d, %d, %d, %u, [%d, %d, %d, %d, %d, %d]]", &d == views[r].data() ? "" : ", ", d.name.c_str(),
                            d.x, d.y, d.sequence, d.colours, d.box[0], d.box[1], d.box[2], d.box[3], d.box[4], d.box[5]);
                fprintf(f, "]");
            }
            fprintf(f, "]}");
        }
        if (tick < ticks)
            gameStateUpdateLogic();
    }
    fprintf(f, "],\n\"direction\": %d, \"sprites\": {", direction);
    auto* pixels = fopen((out + "/sprites.bin").c_str(), "wb");
    size_t offset = 0;
    for (auto& [name, image] : images)
    {
        auto* g1 = GfxGetG1Element(ImageId(image));
        if (g1 == nullptr || g1->width <= 0 || g1->height <= 0)
            continue;
        auto sprite = spritePixels(image);
        fwrite(sprite.indices.data(), 1, sprite.indices.size(), pixels);
        fprintf(f, "%s\"%s\": [%d, %d, %d, %d, %zu]", offset ? ", " : "", name.c_str(), g1->xOffset, g1->yOffset, sprite.width, sprite.height, offset);
        offset += sprite.indices.size();
    }
    fclose(pixels);
    fprintf(f, "},\n\"colours\": {");
    for (auto& [key, image] : colours)
    {
        uint8_t map[256];
        recolour(image, map);
        fprintf(f, "%s\"%u\": [", key == colours.begin()->first ? "" : ",\n", key);
        for (int i = 0; i < 256; i++)
            fprintf(f, "%s%d", i ? "," : "", map[i]);
        fprintf(f, "]");
    }
    fprintf(f, "},\n\"palette\": [");
    for (int i = 0; i < 256; i++)
        fprintf(f, "%s[%d,%d,%d]", i ? "," : "", gPalette[i].red, gPalette[i].green, gPalette[i].blue);
    fprintf(f, "]}\n");
    fclose(f);
    printf("%s: %d frames, %zu pictures\n", object->GetName().c_str(), frames, images.size());
}
