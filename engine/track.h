// Ride track as solid shapes: one cross-section for each track style, swept along the path that the trains take.
#pragma once

#include "scene.h"

#include <openrct2/paint/Paint.h>
#include <vector>

namespace OpenRCT2
{
    struct Ride;
    struct TrackElement;
}

struct PieceSprite
{
    ImageId image;
    int sequence;
    int x, y; // of its top left on screen
};

// Everything the game draws for a whole track piece from one rotation, back to front, without its supports.
// The middle of the piece's first tile stands on the screen's origin.
std::vector<PieceSprite> paintPiece(const OpenRCT2::Ride& ride, const OpenRCT2::TrackElement& track, int direction, int rotation);

struct TrackFace
{
    Surface surface;
    std::vector<Corner> corners; // from the middle of the piece's first tile. u and v count from the sprite's top left.
};

// What one sprite of a track piece covers, seen from VIEW (its direction and the camera's rotation together).
// Null when its style has no cross-section yet, or when the sprite is something else, such as a platform.
const std::vector<TrackFace>* trackFaces(const OpenRCT2::Ride& ride, const OpenRCT2::TrackElement& track, uint32_t image, int view);

// Call after another park is loaded. The next look at each style reads its file again.
void forgetTracks();
