// Draw single track pieces of a ride type, as the game does and as solid shapes, to judge a cross-section:
//   pieces HOME PARK RIDE_TYPE SCALE OUT TRACK_TYPE...
// One row for each track type (a number, with c for a chain): the game's four pictures, each with the solid shape
// from the same side after it, then the solid shape from two sides that the game never shows.
// Prints how much of each outline the other one misses by more than a pixel, and for flat track which colours lie at
// each distance across it (side minus height).
#include "picture.h"
#include "platform.h"
#include "track.h"

#include <algorithm>
#include <cmath>
#include <map>
#include <string>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <openrct2/Context.h>
#include <openrct2/GameState.h>
#include <openrct2/OpenRCT2.h>
#include <openrct2/PlatformEnvironment.h>
#include <openrct2/drawing/Palette.h>
#include <openrct2/ride/Ride.h>
#include <openrct2/ride/RideData.h>
#include <openrct2/ride/Track.h>
#include <openrct2/world/tile_element/TileElement.h>
#include <openrct2/world/tile_element/TrackElement.h>

using namespace OpenRCT2;
using namespace OpenRCT2::Drawing;

static Picture gamePicture(const std::vector<PieceSprite>& sprites)
{
    int left = 1 << 20, top = left;
    int right = -left, bottom = -top;
    std::vector<SpritePixels> pixels;
    for (auto& s : sprites)
    {
        pixels.push_back(spritePixels(s.image.GetIndex()));
        left = std::min(left, s.x), top = std::min(top, s.y);
        right = std::max(right, s.x + pixels.back().width), bottom = std::max(bottom, s.y + pixels.back().height);
    }
    if (sprites.empty())
        return { 0, 0, 1, 1, { 0 } };
    Picture out{ left, top, right - left, bottom - top, {} };
    out.pixels.resize(size_t(out.width) * out.height);
    for (size_t i = 0; i < sprites.size(); i++)
    {
        uint8_t colours[256];
        recolour(ImageId(sprites[i].image.GetIndex(), Colour::brightRed, Colour::yellow), colours);
        for (int y = 0; y < pixels[i].height; y++)
            for (int x = 0; x < pixels[i].width; x++)
                if (uint8_t p = pixels[i].indices[size_t(y) * pixels[i].width + x])
                    out.pixels[size_t(sprites[i].y - top + y) * out.width + (sprites[i].x - left + x)] = colours[p];
    }
    return out;
}

static void printAcross(const std::vector<PieceSprite>& sprites)
{
    std::map<int, std::map<std::string, int>> across;
    for (auto& s : sprites)
    {
        auto p = spritePixels(s.image.GetIndex());
        for (int y = 0; y < p.height; y++)
            for (int x = 0; x < p.width; x++)
                if (int c = p.indices[size_t(y) * p.width + x])
                    across[int(std::floor(s.y + y + .5f + (s.x + x + .5f) / 2))]
                          [c >= 243 && c <= 254 ? "main" : c >= 202 && c <= 213 ? "second" : c >= 46 && c <= 57 ? "third" : std::to_string(c / 12 * 12)]++;
    }
    for (auto& [at, colours] : across)
    {
        printf("  %4d:", at);
        for (auto& [name, count] : colours)
            printf(" %s %d", name.c_str(), count);
        printf("\n");
    }
}

int main(int argc, char** argv)
{
    if (argc < 7)
        return fprintf(stderr, "pieces HOME PARK RIDE_TYPE SCALE OUT TRACK_TYPE...\n"), 2;
    gHome = argv[1];
    int rideType = atoi(argv[3]), scale = atoi(argv[4]);
    gOpenRCT2Headless = true;
    useDiscs();
    auto context = CreateContext();
    if (!startEngine(*context) || !context->LoadParkFromFile(argv[2]))
        return fprintf(stderr, "engine did not start or park did not load\n"), 1;
    auto* ride = RideAllocateAtIndex(RideId::FromUnderlying(200));
    ride->type = ride_type_t(rideType);

    std::vector<std::vector<Picture>> rows;
    for (int i = 6; i < argc; i++)
    {
        TileElement element{};
        element.setType(TileElementType::track);
        auto& track = *element.asTrack();
        track.setTrackType(TrackElemType(atoi(argv[i])));
        track.setRideType(ride->type);
        track.setRideIndex(ride->id);
        track.setHasChain(strchr(argv[i], 'c') != nullptr);
        rows.emplace_back();
        std::vector<SolidFace> solid;
        std::vector<Picture> game;
        for (int rotation = 0; rotation < 4; rotation++)
        {
            auto sprites = paintPiece(*ride, track, 0, rotation);
            printf("%s from %d:", argv[i], rotation);
            for (auto& s : sprites)
                printf(" %u/%d(%d,%d %dx%d)", s.image.GetIndex(), s.sequence, s.x, s.y, spritePixels(s.image.GetIndex()).width,
                       spritePixels(s.image.GetIndex()).height);
            printf("\n");
            if (rotation == 0 && (argc == 7 || track.getTrackType() == TrackElemType::flat))
                printAcross(sprites);
            game.push_back(gamePicture(sprites));
            for (auto& s : sprites)
            {
                track.setSequenceIndex(uint8_t(s.sequence));
                if (auto* faces = trackFaces(*ride, track, s.image.GetIndex(), rotation))
                    for (auto& f : *faces)
                        solid.push_back({ ImageId(s.image.GetIndex(), Colour::brightRed, Colour::yellow), f.surface, f.corners.data(), f.corners.size() });
            }
        }
        for (int rotation = 0; rotation < 4; rotation++)
        {
            auto shape = solidPicture(solid, 90.f * rotation, 30);
            printf("%s from %d: %zu faces, %.1f%% of the game's outline missing, %.1f%% too much\n", argv[i], rotation, solid.size(),
                   missed(game[size_t(rotation)], shape), missed(shape, game[size_t(rotation)]));
            rows.back().push_back(game[size_t(rotation)]), rows.back().push_back(shape);
        }
        rows.back().push_back(solidPicture(solid, 40, 20)), rows.back().push_back(solidPicture(solid, 200, 55));
    }
    writeSheet(argv[5], rows, scale);
}
