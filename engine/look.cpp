// Draw the 3D park from any angle on the Mac, to check it:
//   look HOME PARK OUT TURN ELEVATION SCALE TILE_X TILE_Y WIDTH HEIGHT [TICKS]
// TURN and ELEVATION are degrees. At the game's own angles (TURN 0, 90, 180 or 270, ELEVATION 30, SCALE 1) it also
// writes the game's picture to OUT.game.ppm and says how many pixels agree.
#include "platform.h"
#include "rigs.h"
#include "scene.h"

#include <filesystem>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <openrct2/paint/Paint.h>
#include <openrct2/Context.h>
#include <openrct2/GameState.h>
#include <openrct2/OpenRCT2.h>
#include <openrct2/PlatformEnvironment.h>
#include <openrct2/drawing/NewDrawing.h>
#include <openrct2/drawing/Palette.h>
#include <openrct2/drawing/PaletteIndex.h>
#include <openrct2/drawing/RenderTarget.h>
#include <openrct2/drawing/X8DrawingEngine.h>
#include <openrct2/interface/Viewport.h>
#include <openrct2/object/Object.h>
#include <openrct2/object/ObjectManager.h>
#include <openrct2/ride/Ride.h>
#include <openrct2/ride/RideManager.hpp>
#include <openrct2/ride/TrainManager.h>
#include <openrct2/ride/Vehicle.h>
#include <openrct2/world/Map.h>
#include <openrct2/world/MapSelection.h>
#include <openrct2/world/TileElementsView.h>
#include <openrct2/world/tile_element/LargeSceneryElement.h>
#include <openrct2/world/tile_element/PathElement.h>
#include <openrct2/world/tile_element/SmallSceneryElement.h>
#include <openrct2/world/tile_element/TrackElement.h>
#include <string>
#include <unordered_map>

using namespace OpenRCT2;
using namespace OpenRCT2::Drawing;

static double now()
{
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

// The palette's closest colour to a faint layer of OVER on top of UNDER.
static uint8_t mixed(uint8_t under, uint8_t over)
{
    static std::unordered_map<uint32_t, uint8_t> known;
    auto [found, fresh] = known.try_emplace(uint32_t(under) << 8 | over);
    if (fresh)
    {
        auto &a = gPalette[under], &b = gPalette[over];
        auto mix = [](int x, int y) { return .65 * x + .35 * y; };
        double least = 1e9;
        for (int i = 10; i < 246; i++)
        {
            auto& c = gPalette[i];
            double off = std::pow(c.red - mix(a.red, b.red), 2) + std::pow(c.green - mix(a.green, b.green), 2) + std::pow(c.blue - mix(a.blue, b.blue), 2);
            if (off < least)
                least = off, found->second = uint8_t(i);
        }
    }
    return found->second;
}

static void writePicture(const std::string& path, const std::vector<uint8_t>& pixels, int width, int height)
{
    auto* f = fopen(path.c_str(), "wb");
    fprintf(f, "P6 %d %d 255\n", width, height);
    for (auto p : pixels)
    {
        auto& c = gPalette[p];
        uint8_t rgb[3] = { c.red, c.green, c.blue };
        fwrite(rgb, 1, 3, f);
    }
    fclose(f);
}

int main(int argc, char** argv)
{
    if (argc < 11)
        return fprintf(stderr, "look HOME PARK OUT TURN ELEVATION SCALE TILE_X TILE_Y WIDTH HEIGHT [TICKS] [VIEW_FLAGS] [lit|drawn|off]\n"), 2;
    gHome = argv[1];
    std::string out = argv[3];
    double turn = atof(argv[4]), elevation = atof(argv[5]), scale = atof(argv[6]);
    double middleX = atof(argv[7]) * 32, middleY = atof(argv[8]) * 32;
    int width = atoi(argv[9]), height = atoi(argv[10]), ticks = argc > 11 ? atoi(argv[11]) : 0;
    if (argc > 12)
        setView(uint32_t(strtoul(argv[12], nullptr, 0)));
    if (argc > 13)
        gRigLook = argv[13] == std::string("off") ? RigLook::off : argv[13] == std::string("drawn") ? RigLook::drawn : RigLook::lit;

    gOpenRCT2Headless = true;
    useDiscs();
    auto context = CreateContext();
    if (!startEngine(*context))
        return fprintf(stderr, "engine did not start\n"), 1;
    DrawingEngineInit();
    if (!context->LoadParkFromFile(argv[2]))
        return fprintf(stderr, "park did not load\n"), 1;
    gLegacyScene = LegacyScene::playing;
    for (int i = 0; i < ticks; i++)
        gameStateUpdateLogic();
    UpdatePaletteEffects();
    for (auto& ride : RideManager(getGameState()))
    {
        auto* object = GetContext()->GetObjectManager().GetLoadedObject(ObjectType::ride, ride.subtype);
        printf("ride %d type %d %s, status %d, %d trains of %d cars, station style %d\n", ride.id.ToUnderlying(), int(ride.type),
               object == nullptr ? "none" : std::string(object->GetIdentifier()).c_str(), int(ride.status), int(ride.numTrains),
               int(ride.numCarsPerTrain), int(ride.entranceStyle));
    }
    for (auto& ride : RideManager(getGameState()))
        for (auto& station : ride.getStations())
            for (auto& hut : { station.entrance, station.exit })
                if (!hut.isNull())
                    printf("hut %d %d facing %d, ride %d, style %d\n", hut.x, hut.y, hut.direction, ride.id.ToUnderlying(), ride.entranceStyle);
    auto& objects = GetContext()->GetObjectManager();
    auto unshaped = [](const Object* object, int x, int y, int direction) {
        if (object != nullptr && !std::filesystem::exists(gHome + "/shapes/" + std::string(object->GetIdentifier()) + ".txt"))
            printf("no shape %s at %d %d facing %d\n", std::string(object->GetIdentifier()).c_str(), x, y, direction);
    };
    for (int y = 1; y < getGameState().mapSize.y - 1; y++)
        for (int x = 1; x < getGameState().mapSize.x - 1; x++)
        {
            for (auto* small : TileElementsView<SmallSceneryElement>(TileCoordsXY{ x, y }))
                unshaped(objects.GetLoadedObject(ObjectType::smallScenery, small->getEntryIndex()), x, y, small->getDirection());
            for (auto* path : TileElementsView<PathElement>(TileCoordsXY{ x, y }))
                if (path->hasQueueBanner())
                    printf("banner %d %d facing %d\n", x, y, path->getQueueBannerDirection());
            for (auto* large : TileElementsView<LargeSceneryElement>(TileCoordsXY{ x, y }))
                if (large->getSequenceIndex() == 0)
                    unshaped(objects.GetLoadedObject(ObjectType::largeScenery, large->getEntryIndex()), x, y, large->getDirection());
        }
    for (auto& gate : getGameState().park.entrances)
        printf("gate %d %d facing %d\n", gate.x / 32, gate.y / 32, gate.direction);
    for (int y = 1; y < getGameState().mapSize.y - 1; y++)
        for (int x = 1; x < getGameState().mapSize.x - 1; x++)
            for (auto* track : TileElementsView<TrackElement>(TileCoordsXY{ x, y }))
                if (track->getSequenceIndex() == 0)
                    printf("track %d at %d %d facing %d height %d, ride type %d\n", int(track->getTrackType()), x, y, track->getDirection(),
                           track->getBaseZ(), int(track->getRideType()));
    for (auto* car : TrainManager::View())
    {
        printf("train %d %d height %d pitch %d roll %d, ride %d\n", car->x / 32, car->y / 32, car->z, int(car->pitch), int(car->roll),
               car->ride.ToUnderlying());
    }

    int rotation = int(std::lround(turn / 90)) & 3;
    auto size = getGameState().mapSize;
    if (const char* corners = getenv("MARK")) // X0 Y0 X1 Y1: the tiles that the game's water tool would mark
    {
        sscanf(corners, "%d %d %d %d", &gMapSelectPositionA.x, &gMapSelectPositionA.y, &gMapSelectPositionB.x, &gMapSelectPositionB.y);
        gMapSelectPositionA = gMapSelectPositionA * 32, gMapSelectPositionB = gMapSelectPositionB * 32;
        gMapSelectType = getenv("MARK_TYPE") ? MapSelectType(atoi(getenv("MARK_TYPE"))) : MapSelectType::fullWater;
        gMapSelectFlags.set(MapSelectFlag::enable);
    }
    if (const char* cut = getenv("CLIP")) // HEIGHT X0 Y0 X1 Y1: what the cut-away view shows, with view flag 15
    {
        int height = 255;
        sscanf(cut, "%d %d %d %d %d", &height, &gClipSelectionA.x, &gClipSelectionA.y, &gClipSelectionB.x, &gClipSelectionB.y);
        gClipHeight = uint8_t(height), gClipSelectionA = gClipSelectionA * 32, gClipSelectionB = gClipSelectionB * 32;
    }
    Scene scene;
    double begin = now();
    double from = (turn + 45) * M_PI / 180;
    float eye[2] = { float(middleX + 1e6 * cos(from)), float(middleY + 1e6 * sin(from)) };
    for (int r = 0; r < 4; r++)
    {
        size_t first = scene.faces.size();
        for (int y = 1; y < size.y - 1; y++)
            for (int x = 1; x < size.x - 1; x++)
                addTile(scene, x, y, r);
        scene.faces.erase(
            std::remove_if(scene.faces.begin() + ptrdiff_t(first), scene.faces.end(), [&](Face& f) { return r != rotation && !f.always; }),
            scene.faces.end());
    }
    double fixed = now();
    size_t fixedFaces = scene.faces.size();
    for (int y = 1; y < size.y - 1; y++)
        for (int x = 1; x < size.x - 1; x++)
            addEntities(scene, x, y, rotation, eye);
    printf("map %d by %d: %zu fixed faces, all rotations in %.1f ms, %zu moving faces in %.1f ms\n", size.x, size.y, fixedFaces, fixed - begin,
        scene.faces.size() - fixedFaces, now() - fixed);
    for (auto& f : scene.faces)
        for (uint32_t i = 0; f.turns && i < f.count; i++)
            turnToEye(f, scene.corners[f.first + i], eye);

    double a = turn * M_PI / 180, e = elevation * M_PI / 180, r2 = std::sqrt(2.);
    auto see = [&](double x, double y, double z, double p[3]) {
        double tx = x * cos(a) + y * sin(a), ty = -x * sin(a) + y * cos(a), tz = z * kTrueHeight;
        p[0] = (ty - tx) * scale;
        p[1] = ((tx + ty) * sin(e) - tz * r2 * cos(e)) * scale;
        p[2] = (tx + ty) / r2 * cos(e) + tz * sin(e);
    };
    double middle[3];
    see(middleX, middleY, TileElementHeight({ int(middleX), int(middleY) }), middle);
    double left = std::floor(middle[0] - width / 2.), top = std::floor(middle[1] - height / 2.);

    std::vector<uint8_t> pixels(size_t(width) * height);
    std::vector<float> depth(pixels.size(), -1e9f);
    std::unordered_map<uint32_t, SpritePixels> sprites;
    std::vector<uint8_t> solid;
    for (int pass = 0; pass < 3; pass++)
    {
        bool seeThrough = pass == 1;
        if (pass == 2)
            solid = pixels;
        for (auto& face : scene.faces)
        {
            if (pass != (face.surface == Surface::transparent ? 1 : face.surface == Surface::faint ? 2 : 0))
                continue;
            std::vector<std::array<double, 5>> at(face.count);
            double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
            for (int i = 0; i < face.count; i++)
            {
                auto& c = scene.corners[face.first + i];
                see(c.x, c.y, c.z, at[i].data());
                at[i][0] -= left, at[i][1] -= top;
                at[i][3] = c.u, at[i][4] = c.v;
                x0 = std::min(x0, at[i][0]), x1 = std::max(x1, at[i][0]);
                y0 = std::min(y0, at[i][1]), y1 = std::max(y1, at[i][1]);
            }
            if (x1 < 0 || y1 < 0 || x0 >= width || y0 >= height)
                continue;
            auto found = sprites.find(face.image.GetIndex());
            if (found == sprites.end())
                found = sprites.emplace(face.image.GetIndex(), spritePixels(face.image.GetIndex())).first;
            auto& sprite = found->second;
            uint8_t colours[256];
            recolour(face.image, colours);
            for (int t = 1; t + 1 < face.count; t++)
            {
                auto &p = at[0], &q = at[t], &r = at[t + 1];
                double area = (q[0] - p[0]) * (r[1] - p[1]) - (r[0] - p[0]) * (q[1] - p[1]);
                if (std::abs(area) < 1e-9 || (face.always && area > 0))
                    continue;
                int fromX = std::max(0, int(std::floor(std::min({ p[0], q[0], r[0] })))),
                    toX = std::min(width - 1, int(std::ceil(std::max({ p[0], q[0], r[0] })))),
                    fromY = std::max(0, int(std::floor(std::min({ p[1], q[1], r[1] })))),
                    toY = std::min(height - 1, int(std::ceil(std::max({ p[1], q[1], r[1] }))));
                for (int y = fromY; y <= toY; y++)
                    for (int x = fromX; x <= toX; x++)
                    {
                        double cx = x + .5, cy = y + .5;
                        double wq = ((cx - p[0]) * (r[1] - p[1]) - (r[0] - p[0]) * (cy - p[1])) / area;
                        double wr = ((q[0] - p[0]) * (cy - p[1]) - (cx - p[0]) * (q[1] - p[1])) / area;
                        double wp = 1 - wq - wr;
                        if (wp < -1e-6 || wq < -1e-6 || wr < -1e-6)
                            continue;
                        size_t i = size_t(y) * width + x;
                        float d = float(wp * p[2] + wq * q[2] + wr * r[2]);
                        if (d <= depth[i])
                            continue;
                        int u = std::clamp(int(std::floor(wp * p[3] + wq * q[3] + wr * r[3])), 0, sprite.width - 1);
                        int v = std::clamp(int(std::floor(wp * p[4] + wq * q[4] + wr * r[4])), 0, sprite.height - 1);
                        auto texel = [&](int tu, int tv) { return sprite.indices[size_t(tv) * sprite.width + tu]; };
                        uint8_t index = texel(u, v);
                        for (int step = 1; index == 0 && face.surface == Surface::solid && step < 8; step++)
                            for (auto [du, dv] : { std::pair{ step, 0 }, { -step, 0 }, { 0, step }, { 0, -step } })
                                if (index == 0 && u + du >= 0 && u + du < sprite.width && v + dv >= 0 && v + dv < sprite.height)
                                    index = texel(u + du, v + dv);
                        if (index == 0)
                            continue;
                        pixels[i] = seeThrough ? colours[pixels[i]] : colours[index];
                        if (pass == 2)
                            pixels[i] = mixed(solid[i], colours[index]);
                        depth[i] = d;
                    }
            }
        }
    }
    writePicture(out, pixels, width, height);

    if (std::fmod(turn, 90) != 0 || elevation != 30 || scale != 1)
        return 0;
    std::vector<uint8_t> game(pixels.size());
    RenderTarget rt;
    rt.bits = reinterpret_cast<PaletteIndex*>(game.data());
    rt.width = width, rt.height = height;
    X8DrawingEngine engine(context->GetUiContext());
    rt.DrawingEngine = &engine;
    Viewport view{};
    view.width = width, view.height = height;
    view.viewPos = { int(left), int(top) };
    view.rotation = uint8_t(rotation);
    view.flags = { ViewportFlag::transparentBackground };
    engine.BeginDraw();
    ViewportRender(rt, &view);
    engine.EndDraw();
    writePicture(out + ".game.ppm", game, width, height);
    size_t same = 0;
    for (size_t i = 0; i < game.size(); i++)
        same += game[i] == pixels[i];
    printf("%.1f%% of pixels are the same as the game's\n", 100. * same / game.size());
}
