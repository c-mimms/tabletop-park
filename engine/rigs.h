// Models with textures of their own, for objects whose parts move. The game's sprite only says which moment to show.
#pragma once

#include "scene.h"

#include <array>
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace OpenRCT2
{
    class Object;
}

enum class RigLook : uint8_t
{
    lit,   // the engine lights each face by where it points
    drawn, // the light of the original sprites, baked in
    off,   // sprites laid over a shape
};
extern RigLook gRigLook;

struct RigFace
{
    int texture;
    bool cutOut;
    std::vector<std::array<float, 5>> corners; // x, y, z, u, v
};
using RigPose = std::array<float, 12>; // three rows: where x, y and z go, and how far it moves
struct RigPart
{
    std::vector<std::vector<RigPose>> places; // a pose for each moment, or one for all
    std::vector<RigFace> faces;
};
struct RigPiece // drawn once for each sprite that it stands in for
{
    std::unordered_map<std::string, int> moments; // the pictures of view 0
    int sequence = 1;                             // the one tile that shows it
    bool moves = false;                           // as in ShapePicture
    int x = 0, y = 0;
    std::vector<RigPart> parts;
};
struct Rig
{
    float sunX = 0, sunY = 0, sunZ = 1, sunSteps = 0;
    std::vector<RigPiece> pieces;
    std::unordered_set<std::string> replaced; // the pictures of all views
};

const Rig* rigOf(const OpenRCT2::Object& object);

// The number of a texture as a picture, STEPS shades brighter than it is without any light.
uint32_t rigPicture(int texture, float steps);
bool isRigPicture(uint32_t image);
std::optional<SpritePixels> rigPixels(uint32_t image);
