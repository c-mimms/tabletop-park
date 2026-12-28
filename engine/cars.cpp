// Write down the pictures of a ride's cars on flat track, with every row of riders:
//   cars HOME OBJECT OUT_FOLDER
// Writes sprites.json and sprites.bin like stand does. Each car type is a frame; its views are the car at headings 0, 8, 16 and 24.
// "headings" lists all 32: [image, rows of riders...] for each car type.
// The "steps" pictures that follow each one show it swinging or its wheels turning.
#include "platform.h"
#include "scene.h"

#include <cstdio>
#include <filesystem>
#include <map>
#include <openrct2/Context.h>
#include <openrct2/OpenRCT2.h>
#include <openrct2/PlatformEnvironment.h>
#include <openrct2/drawing/Drawing.Sprite.h>
#include <openrct2/drawing/Drawing.h>
#include <openrct2/drawing/G1Element.h>
#include <openrct2/drawing/Palette.h>
#include <openrct2/object/Object.h>
#include <openrct2/object/ObjectManager.h>
#include <openrct2/ride/CarEntry.h>
#include <openrct2/ride/Ride.h>
#include <openrct2/ride/RideEntry.h>
#include <openrct2/ride/Vehicle.h>
#include <string>

using namespace OpenRCT2;
using namespace OpenRCT2::Drawing;

// Riders of a spinning car sit across from each other in twos. One picture shows them on one diagonal, one on the other.
static uint32_t spinningRiders(uint32_t row, int view)
{
    return row == 0 ? 0 : 183 * (1 + (row - 1 + view) % 2);
}

int main(int count, char** words)
{
    if (count != 4)
        return fprintf(stderr, "cars HOME OBJECT OUT_FOLDER\n"), 2;
    gHome = words[1];
    std::string out = words[3];
    gOpenRCT2Headless = true;
    useDiscs();
    auto context = CreateContext();
    if (!startEngine(*context) || !context->LoadParkFromFile(gHome + "/rct1/Scenarios/sc0.sc4"))
        return fprintf(stderr, "engine did not start\n"), 1;
    auto& objects = context->GetObjectManager();
    auto* object = objects.LoadObject(words[2]);
    if (object == nullptr || object->GetObjectType() != ObjectType::ride)
        return fprintf(stderr, "no ride %s\n", words[2]), 1;
    auto* ride = GetRideEntryByIndex(objects.GetLoadedObjectEntryIndex(object));

    std::filesystem::create_directories(out);
    std::map<uint32_t, ImageId> images;
    std::string frames, headings;
    for (size_t c = 0; c < std::size(ride->Cars); c++)
    {
        auto& car = ride->Cars[c];
        if (!car.groupEnabled(SpriteGroupType::slopeFlat))
            continue;
        bool moves = car.flags.has(CarEntryFlag::hasVehicleAnimation), strokes = car.flags.has(CarEntryFlag::hasRiderAnimation);
        std::string views, all;
        for (int heading = 0; heading < 32; heading++)
        {
            bool spins = car.paintStyle == VehiclePaintStyle::spinningCars;
            bool floats = car.paintStyle == VehiclePaintStyle::riverRapids;
            uint32_t base = floats ? car.baseImageId + heading % 8 : spins ? car.baseImageId : car.getSpriteOffset(SpriteGroupType::slopeFlat, heading, 0);
            uint32_t steps = floats ? 1 : spins ? 4 : std::max<uint32_t>(car.baseNumFrames, moves ? car.animationFrames : 1);
            std::string layers, names;
            for (uint32_t row = 0; row <= car.numSeatingRows; row++)
            {
                uint32_t image = base + (floats ? (row ? raftRiders(row - 1, heading / 8) : 0) : spins ? spinningRiders(row, heading / 8) : row * car.numCarImages);
                for (uint32_t step = 0; step < steps; step++)
                    images[image + step] = row == 0 ? ImageId(image + step, Colour::brightRed, Colour::yellow, Colour::lightBlue)
                                                    : ImageId(image + step, Colour(6 + row * 4), Colour(8 + row * 4));
                auto name = "\"o" + std::to_string(image - ride->images_offset) + "\"";
                names += (row ? ", " : "") + name;
                layers += (row ? ", [" : "[") + name + ", 0, 0, 0, " + std::to_string(row) + ", [0, 0, 0, 0, 0, 0]]";
            }
            all += (heading ? ", [" : "[") + names + "]";
            if (heading % 8 == 0)
                views += (heading ? ", [" : "[") + layers + "]";
        }
        frames += (frames.empty() ? "" : ",\n") + ("{\"frame\": " + std::to_string(c) + ", \"views\": [" + views + "]}");
        headings += (headings.empty() ? "" : ",\n") + ("{\"car\": " + std::to_string(c) + ", \"rows\": " + std::to_string(car.numSeatingRows)
            + ", \"images\": " + std::to_string(car.numCarImages) + ", \"steps\": " + std::to_string(car.baseNumFrames)
            + ", \"moves\": " + std::to_string(moves ? car.animationFrames : 0) + ", \"strokes\": " + (strokes ? "true" : "false")
            + ", \"animation\": " + std::to_string(int(car.animation)) + ", \"pictures\": [" + all + "]}");
    }
    auto* f = fopen((out + "/sprites.json").c_str(), "w");
    auto* pixels = fopen((out + "/sprites.bin").c_str(), "wb");
    fprintf(f, "{\"object\": \"%s\", \"name\": \"%s\", \"direction\": 0, \"frames\": [%s],\n\"headings\": [%s],\n\"sprites\": {", words[2],
            object->GetName().c_str(), frames.c_str(), headings.c_str());
    size_t offset = 0;
    std::map<uint32_t, ImageId> colours;
    for (auto& [image, coloured] : images)
    {
        auto* g1 = GfxGetG1Element(ImageId(image));
        if (g1 == nullptr || g1->width <= 0 || g1->height <= 0)
            continue;
        auto sprite = spritePixels(image);
        fwrite(sprite.indices.data(), 1, sprite.indices.size(), pixels);
        fprintf(f, "%s\"o%u\": [%d, %d, %d, %d, %zu]", offset ? ", " : "", image - ride->images_offset, g1->xOffset, g1->yOffset, sprite.width,
                sprite.height, offset);
        offset += sprite.indices.size();
    }
    fclose(pixels);
    for (uint32_t row = 0; row < 9; row++)
        colours[row] = row == 0 ? ImageId(0, Colour::brightRed, Colour::yellow, Colour::lightBlue) : ImageId(0, Colour(6 + row * 4), Colour(8 + row * 4));
    fprintf(f, "},\n\"colours\": {");
    for (auto& [row, image] : colours)
    {
        uint8_t map[256];
        recolour(image, map);
        fprintf(f, "%s\"%u\": [", row ? ",\n" : "", row);
        for (int i = 0; i < 256; i++)
            fprintf(f, "%s%d", i ? "," : "", map[i]);
        fprintf(f, "]");
    }
    fprintf(f, "},\n\"palette\": [");
    for (int i = 0; i < 256; i++)
        fprintf(f, "%s[%d,%d,%d]", i ? "," : "", gPalette[i].red, gPalette[i].green, gPalette[i].blue);
    fprintf(f, "]}\n");
    fclose(f);
    printf("%s: %zu pictures\n", object->GetName().c_str(), images.size());
}
