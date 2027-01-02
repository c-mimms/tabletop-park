// The park as textured 3D surfaces, taken from the engine's own drawing records.
// Lengths are game units: a tile is 32 across, and z must be multiplied by kTrueHeight to stand true.
#pragma once

#include <cstdint>
#include <openrct2/drawing/ImageId.hpp>
#include <vector>

constexpr float kTrueHeight = 0.8165f;

struct Corner
{
    float x, y, z;
    float u, v; // pixels from the sprite's top left
    float side = 0, ahead = 0; // from the face's anchor, seen from the camera: used when it turns
};

enum class Surface : uint8_t
{
    solid,       // terrain: gaps in the sprite are filled in
    cutOut,      // transparent pixels show what is behind
    transparent, // tints what is behind
    faint,       // made see-through by a view option: a thin layer of its own colours
};

struct Face
{
    ImageId image;
    Surface surface;
    uint8_t count; // corners of a convex polygon, anticlockwise from the side that the sprite shows
    uint32_t first;
    uint8_t what = 0; // the game's ViewportInteractionItem
    bool ghost = false; // a piece being placed
    bool seeThrough = false; // faint by a view option: the pointer goes through it
    bool always = false; // the same from everywhere and one-sided. Others belong to one rotation.
    bool turns = false; // stands upright on its anchor and turns to the viewer
    float anchorX = 0, anchorY = 0;
    int16_t tileX = 0, tileY = 0; // everything of one tile changes rotation together
};

struct Scene
{
    std::vector<Corner> corners;
    std::vector<Face> faces;
    void clear()
    {
        corners.clear();
        faces.clear();
    }
};

// The game's ViewportFlags: which kinds of things are hidden, or drawn faintly.
void setView(uint32_t flags);
bool isCutAway(int tileX, int tileY, int z); // by the cut-away view

// Add what one tile looks like from a rotation: its fixed elements, or the guests, staff and vehicles on it.
// Ground, walls and roofs that "always" show come from just one of the four rotations, so call it for all of them.
void addTile(Scene& scene, int tileX, int tileY, int rotation);
// EYE is where the viewer is, x and y: guests and vehicles have more than four drawn directions.
void addEntities(Scene& scene, int tileX, int tileY, int rotation, const float eye[2]);

// What a ray can meet: "things" leaves out people and cars, "ground" leaves all but land, water and paths.
enum class Reach { everything, things, ground };

// Where a ray meets one tile, in lengths of "direction" from "origin", or a negative number. "what" is what it meets.
float meetTile(
    const float origin[3], const float direction[3], const float eye[2], int tileX, int tileY, int rotation, Reach reach, uint8_t& what);

// Move a corner of a face that turns to where it is for this viewer.
void turnToEye(const Face& face, Corner& corner, const float eye[2]);

struct SpritePixels
{
    int width, height;
    std::vector<uint8_t> indices; // palette index, 0 where transparent
};
SpritePixels spritePixels(uint32_t image);

// Call after another park is loaded: it gives the numbers of the old park's pictures to its own.
void forgetPictures();

// Which palette entry each sprite index becomes under the image's recolouring.
void recolour(ImageId image, uint8_t out[256]);

// A river rapids boat fills opposite quarters first. Each quarter has its own set of 72 pictures.
inline uint32_t raftRiders(uint32_t row, uint32_t quarter)
{
    constexpr uint32_t kOrder[] = { 0, 2, 1, 3 };
    return 72 * (1 + (kOrder[row & 3] + quarter) % 4);
}
