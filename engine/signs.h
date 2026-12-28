#pragma once

#include "scene.h"

#include <openrct2/drawing/ImageId.hpp>
#include <optional>
#include <string_view>
#include <vector>

struct PaintStruct;

// Pictures of our own that the game does not have. Their numbers start above all of the game's.
constexpr uint32_t kOwnPictures = 1u << 24;
std::optional<SpritePixels> ownPicture(uint32_t image);
ImageId plainColour(uint8_t index);

// The game slants the text of a scrolling sign into a picture. This is the same text before that.
struct ScrollingLetter
{
    int column; // from the first column that shows
    ImageId picture;
};
struct ScrollingSign
{
    int mode;
    std::vector<ScrollingLetter> letters;
};
constexpr int kLetterSize = 8;
bool isScrollingText(uint32_t image);
std::optional<ScrollingSign> scrollingSign(const PaintStruct& ps, int rotation);

// One letter of a sign with 3D letters. Rows go down from the top.
struct BlockLetter
{
    std::vector<std::string_view> rows;
    int above;      // rows above the line the letters stand on
    bool halfLower; // the game rounds every other letter down to a whole pixel
    bool vertical;
};
std::optional<BlockLetter> blockLetter(const PaintStruct& ps, uint32_t image);
