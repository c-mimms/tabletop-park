// Draw one ride car standing in every way the track can hold it, as the game does and as a solid shape:
//   poses HOME OBJECT CAR_TYPE RIDERS SCALE OUT [HEADING...] -- PITCH[:ROLL[:SWING[:SPIN[:STEP]]]]...
// PITCH, ROLL, SWING, SPIN and STEP (of wheels that turn) are the game's numbers. One row for each, the headings 0, 4, 8, 12, 20 and 28 across unless others are given:
// the game's picture, then the solid shape. Prints how much of each outline the other misses by more than a pixel.
#include "picture.h"
#include "platform.h"

#include <cstdlib>
#include <cstring>
#include <openrct2/Context.h>
#include <openrct2/GameState.h>
#include <openrct2/OpenRCT2.h>
#include <openrct2/PlatformEnvironment.h>
#include <openrct2/drawing/NewDrawing.h>
#include <openrct2/drawing/RenderTarget.h>
#include <openrct2/drawing/X8DrawingEngine.h>
#include <openrct2/entity/EntityRegistry.h>
#include <openrct2/object/Object.h>
#include <openrct2/object/ObjectManager.h>
#include <openrct2/paint/Paint.Entity.h>
#include <openrct2/paint/Paint.h>
#include <openrct2/ride/Ride.h>
#include <openrct2/ride/Vehicle.h>
#include <string>

using namespace OpenRCT2;
using namespace OpenRCT2::Drawing;

constexpr int kTile = 60, kHeight = 480, kSize = 120;

static Picture gamePicture(X8DrawingEngine& engine)
{
    int middleY = (kTile * 32 + 16) - kHeight;
    Picture out{ -kSize / 2, middleY - kSize / 2, kSize, kSize, std::vector<uint8_t>(size_t(kSize) * kSize) };
    RenderTarget rt;
    rt.bits = reinterpret_cast<PaletteIndex*>(out.pixels.data());
    rt.x = rt.cullingX = out.left, rt.y = rt.cullingY = out.top;
    rt.width = rt.height = rt.cullingWidth = rt.cullingHeight = kSize;
    rt.DrawingEngine = &engine;
    auto* session = PaintSessionAlloc(rt, { ViewportFlag::transparentBackground }, 0);
    EntityPaintSetup(*session, { kTile * 32, kTile * 32 });
    PaintSessionArrange(*session);
    engine.BeginDraw();
    PaintDrawStructs(*session);
    engine.EndDraw();
    PaintSessionFree(session);
    return out;
}

int main(int argc, char** argv)
{
    int split = 1;
    while (split < argc && strcmp(argv[split], "--") != 0)
        split++;
    if (split < 7 || split + 1 >= argc)
        return fprintf(stderr, "poses HOME OBJECT CAR_TYPE RIDERS SCALE OUT [HEADING...] -- PITCH[:ROLL[:SWING[:SPIN[:STEP]]]]...\n"), 2;
    gHome = argv[1];
    gOpenRCT2Headless = true;
    useDiscs();
    auto context = CreateContext();
    if (!startEngine(*context))
        return fprintf(stderr, "engine did not start\n"), 1;
    DrawingEngineInit();
    if (!context->LoadParkFromFile(gHome + "/rct1/Scenarios/sc0.sc4"))
        return fprintf(stderr, "park did not load\n"), 1;
    auto& objects = context->GetObjectManager();
    auto* object = objects.LoadObject(argv[2]);
    if (object == nullptr || object->GetObjectType() != ObjectType::ride)
        return fprintf(stderr, "no ride %s\n", argv[2]), 1;
    auto* ride = RideAllocateAtIndex(RideId::FromUnderlying(200));
    ride->type = RIDE_TYPE_LOOPING_ROLLER_COASTER;
    ride->subtype = objects.GetLoadedObjectEntryIndex(object);
    auto* car = getGameState().entities.createEntity<Vehicle>();
    car->ride = ride->id;
    car->ride_subtype = ride->subtype;
    car->vehicle_type = uint8_t(atoi(argv[3]));
    car->num_peeps = uint8_t(atoi(argv[4]));
    car->colours = { Colour::brightRed, Colour::yellow, Colour::lightBlue };
    for (size_t i = 0; i < std::size(car->peep_tshirt_colours); i++)
        car->peep_tshirt_colours[i] = Colour(6 + i * 3);
    car->moveToAndUpdateSpatialIndex({ kTile * 32 + 16, kTile * 32 + 16, kHeight });

    std::vector<int> headings;
    for (int i = 7; i < split; i++)
        headings.push_back(atoi(argv[i]));
    if (headings.empty())
        headings = { 0, 4, 8, 12, 20, 28 };
    X8DrawingEngine engine(context->GetUiContext());
    std::vector<std::vector<Picture>> rows;
    for (int i = split + 1; i < argc; i++)
    {
        car->pitch = VehiclePitch(atoi(argv[i]));
        auto* roll = strchr(argv[i], ':');
        car->roll = VehicleRoll(roll ? atoi(roll + 1) : 0);
        auto* swing = roll ? strchr(roll + 1, ':') : nullptr;
        car->SwingSprite = uint8_t(swing ? atoi(swing + 1) : 0);
        auto* spin = swing ? strchr(swing + 1, ':') : nullptr;
        car->spin_sprite = uint8_t(spin ? atoi(spin + 1) : 0);
        auto* step = spin ? strchr(spin + 1, ':') : nullptr;
        car->animation_frame = uint8_t(step ? atoi(step + 1) : 0);
        rows.emplace_back();
        printf("%-6s", argv[i]);
        for (int heading : headings)
        {
            car->orientation = uint8_t(heading);
            auto game = gamePicture(engine);
            Scene scene;
            float eye[2] = { 1e6f, 1e6f };
            addEntities(scene, kTile, kTile, 0, eye);
            std::vector<SolidFace> faces;
            for (auto& f : scene.faces)
                faces.push_back({ f.image, f.surface, &scene.corners[f.first], f.count });
            auto shape = solidPicture(faces, 0, 30);
            printf("  %2d: %4.1f %4.1f", heading, missed(game, shape), missed(shape, game));
            Picture framed{ game.left, game.top, kSize, kSize, std::vector<uint8_t>(game.pixels.size()) };
            for (int y = 0; y < shape.height; y++)
                for (int x = 0; x < shape.width; x++)
                {
                    int tx = x + shape.left - game.left, ty = y + shape.top - game.top;
                    if (tx >= 0 && ty >= 0 && tx < kSize && ty < kSize)
                        framed.pixels[size_t(ty) * kSize + tx] = shape.pixels[size_t(y) * shape.width + x];
                }
            for (auto* p : { &game, &framed })
            {
                Picture small{ 0, 0, 70, 70, {} };
                for (int y = 25; y < 95; y++)
                    small.pixels.insert(small.pixels.end(), &p->pixels[size_t(y - 5) * kSize + 25], &p->pixels[size_t(y - 5) * kSize + 95]);
                rows.back().push_back(small);
            }
        }
        printf("\n");
    }
    writeSheet(argv[6], rows, atoi(argv[5]));
}
