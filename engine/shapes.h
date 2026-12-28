// Shapes made by hand for rides, shops and scenery. The game's own sprites are laid over them.
#pragma once

#include "pose.h"

#include <memory>
#include <openrct2/paint/Paint.h>
#include <string>
#include <unordered_map>
#include <vector>

namespace OpenRCT2
{
    class Object;
    class StationObject;
    struct Ride;
    struct TrackElement;
}

// Which object a sprite belongs to and how that object stands: the middle of its first tile, and a quarter turn.
struct Stance
{
    const OpenRCT2::Object* object = nullptr;
    int x = 0, y = 0, z = 0;
    int direction = 0;
    int sequence = 0; // which of its tiles paints the sprite. For a station's huts: 0 the entrance, 1 the exit, then the platform roofs
    bool turns = false; // it is round and always shows the viewer the same side: the cabin of a tower ride
};
Stance stanceOf(const PaintStruct& ps, int rotation);

// Which picture of a station style's platform roof this is, or -1. Two sets of six: low and tall. In each set the first
// three are for a track along x in rotation 0 (back, back with a fence, front) and the others for one along y.
int coverPicture(const OpenRCT2::StationObject& style, uint32_t image);
constexpr int kCoverSequence = 2; // and 3 for a tall one
bool isTower(const OpenRCT2::Ride& ride);
CoordsXY firstTile(const OpenRCT2::TrackElement& track, CoordsXY tile);

// "o5" is the object's sixth picture. "g21994" is one of the game's shared pictures.
// "sign" is any scrolling text.
std::string pictureName(const Stance& stance, uint32_t image);

struct ShapeFace
{
    enum Kind : char
    {
        solid = 's',    // gaps in the sprite are filled in
        cutOut = 'c',
        upright = 'b', // the whole sprite stands on its one corner and turns to the viewer
    } kind;
    enum Source : char
    {
        own = '-',
        shift = 's', // the pixels that lie u, v further on
        pixel = 'p', // one colour, that of the pixel at u, v on screen from the object's origin
    } source;
    float u, v;
    std::vector<float> corners; // x, y, z of each
};
struct ShapePicture
{
    int sequence; // the one tile that shows it. The others paint the same again.
    std::shared_ptr<const std::vector<ShapeFace>> faces;
    bool moves = false; // the ride moves it along the object's x and z
    int x = 0, y = 0;   // then it belongs here on screen from the object's origin
};

// What a picture covers when the object is seen from VIEW (its direction and the camera's rotation together).
const ShapePicture* shapePicture(const Stance& stance, uint32_t image, int view);

// How far a ride's cars lean. Known once one of its pictures was asked for.
Lean leanOf(const Stance& stance);

// Poles, wooden frames and station platforms, which belong to no object. Rotation 0 shows nearly all of each. Only
// the lights at a station's ends have more to show, in rotation 2. Sequence 0 is measured from the back corner of the
// tile, 1 from where the picture stands.
bool isSupport(uint32_t image);
const ShapePicture* supportPicture(uint32_t image, int rotation);

// Call after another park is loaded. The next look at each object reads its file again.
void forgetShapes();
