#include "signs.h"

#include "letters.h"
#include "scrolls.h"

#include <algorithm>
#include <cmath>
#include <openrct2/Context.h>
#include <openrct2/GameState.h>
#include <openrct2/SpriteIds.h>
#include <openrct2/config/Config.h>
#include <openrct2/core/CodepointView.hpp>
#include <openrct2/core/String.hpp>
#include <openrct2/drawing/ColourMap.h>
#include <openrct2/drawing/Drawing.Sprite.h>
#include <openrct2/drawing/Drawing.String.h>
#include <openrct2/drawing/Drawing.h>
#include <openrct2/drawing/Font.h>
#include <openrct2/drawing/G1Element.h>
#include <openrct2/drawing/RenderTarget.h>
#include <openrct2/drawing/ScrollingText.h>
#include <openrct2/drawing/TextColour.h>
#include <openrct2/localisation/FormatCodes.h>
#include <openrct2/localisation/Formatting.h>
#include <openrct2/localisation/Language.h>
#include <openrct2/localisation/StringIds.h>
#include <openrct2/object/BannerSceneryEntry.h>
#include <openrct2/object/EntranceObject.h>
#include <openrct2/object/LargeSceneryEntry.h>
#include <openrct2/object/ObjectManager.h>
#include <openrct2/object/StationObject.h>
#include <openrct2/object/WallSceneryEntry.h>
#include <openrct2/paint/Paint.h>
#include <openrct2/ride/Ride.h>
#include <openrct2/world/Banner.h>
#include <openrct2/world/Footpath.h>
#include <openrct2/world/tile_element/BannerElement.h>
#include <openrct2/world/tile_element/EntranceElement.h>
#include <openrct2/world/tile_element/LargeSceneryElement.h>
#include <openrct2/world/tile_element/PathElement.h>
#include <openrct2/world/tile_element/TileElement.h>
#include <openrct2/world/tile_element/WallElement.h>

using namespace OpenRCT2;
using namespace OpenRCT2::Drawing;

namespace
{
    constexpr uint32_t kTextPictures = kOwnPictures, kPlainPictures = kOwnPictures + (1u << 20);
    constexpr int kPlainSize = 4;
    constexpr int kMostColumns = 80;

    struct Words
    {
        int mode;
        u8string text;
        PaletteIndex colour = PaletteIndex::transparent;
        bool goesAround = false;
    };

    Words rideWords(int mode, const Ride& ride)
    {
        bool open = ride.status == RideStatus::open && !ride.flags.has(RideFlag::brokenDown);
        return { mode, open ? ScrollingText::kRideBannerColourPrefix + ride.getName() : u8string(LanguageGetString(STR_RIDE_ENTRANCE_CLOSED)) };
    }

    // The painters of these signs choose the text, the colour and the mode. This repeats their choices.
    std::optional<Words> wordsOf(const PaintStruct& ps, int rotation)
    {
        auto turned = [&](int direction) { return (direction + rotation) & 3; };
        auto shade = [&](Colour colour, int direction) {
            auto map = getColourMap(ps.Element->isGhost() ? Colour::grey : colour);
            return direction == 0 ? map.midDark : map.light;
        };
        if (auto* wall = ps.Element->asWall(); wall != nullptr && wall->getEntry() != nullptr && wall->getBanner() != nullptr)
        {
            int direction = turned(wall->getDirection());
            return Words{ wall->getEntry()->scrolling_mode + ((direction + 1) & 3), wall->getBanner()->getText(),
                          shade(wall->getSecondaryColour(), direction) };
        }
        if (auto* large = ps.Element->asLargeScenery(); large != nullptr && large->getEntry() != nullptr && large->getBanner() != nullptr)
        {
            int direction = turned(large->getDirection());
            return Words{ large->getEntry()->scrolling_mode + ((direction + 1) & 3), large->getBanner()->getText(),
                          shade(large->getSecondaryColour(), direction) };
        }
        if (auto* banner = ps.Element->asBanner(); banner != nullptr && banner->getEntry() != nullptr && banner->getBanner() != nullptr)
            return Words{ banner->getEntry()->scrolling_mode + ((turned(banner->getPosition()) + 1) & 3), banner->getBanner()->getTextWithColour() };
        if (auto* path = ps.Element->asPath())
        {
            auto* ride = GetRide(path->getRideIndex());
            auto* railings = path->getRailingsDescriptor();
            if (ride != nullptr && railings != nullptr)
                return rideWords(railings->scrollingMode + ((turned(path->getQueueBannerDirection()) + 3) & 3), *ride);
        }
        if (auto* entrance = ps.Element->asEntrance())
        {
            if (entrance->getEntranceType() == EntranceType::parkEntrance)
            {
                auto* gate = GetContext()->GetObjectManager().GetLoadedObject<EntranceObject>(entrance->getEntryIndex());
                auto& park = getGameState().park;
                if (gate != nullptr)
                    return Words{ gate->GetScrollingMode() + turned(entrance->getDirection()) / 2,
                                  park.flags.has(ParkFlag::parkOpen) ? ScrollingText::kParkBannerColourPrefix + park.name
                                                                    : u8string(LanguageGetString(STR_BANNER_TEXT_CLOSED)) };
            }
            else if (auto* ride = GetRide(entrance->getRideIndex()); ride != nullptr && ride->getStationObject() != nullptr)
            {
                auto words = rideWords(ride->getStationObject()->ScrollingMode, *ride);
                words.goesAround = true;
                return words;
            }
        }
        return std::nullopt;
    }
}

bool isScrollingText(uint32_t image)
{
    return image >= SPR_SCROLLING_TEXT_START && image < SPR_SCROLLING_TEXT_END;
}

ImageId plainColour(uint8_t index)
{
    return ImageId(kPlainPictures + index);
}

std::optional<SpritePixels> ownPicture(uint32_t image)
{
    if (image < kOwnPictures || image == kImageIndexUndefined)
        return std::nullopt;
    if (image >= kPlainPictures)
        return SpritePixels{ kPlainSize, kPlainSize, std::vector<uint8_t>(kPlainSize * kPlainSize, uint8_t(image - kPlainPictures)) };
    SpritePixels out{ kLetterSize, kLetterSize, std::vector<uint8_t>(kLetterSize * kLetterSize) };
    RenderTarget rt;
    rt.bits = reinterpret_cast<PaletteIndex*>(out.indices.data());
    rt.width = rt.cullingWidth = rt.height = rt.cullingHeight = kLetterSize;
    uint32_t glyph = (image - kTextPictures) >> 8;
    GfxDrawSpriteSoftware(rt, ImageId(SPR_FONTS_BEGIN + EnumValue(FontStyle::tiny) * SPR_FONTS_GLYPH_COUNT + glyph), { -1, 0 });
    for (auto& pixel : out.indices)
        pixel = pixel == uint8_t(PaletteIndex::fontFill) ? uint8_t(image) : 0;
    return out;
}

std::optional<ScrollingSign> scrollingSign(const PaintStruct& ps, int rotation)
{
    auto words = ps.Element == nullptr ? std::nullopt : wordsOf(ps, rotation);
    if (!words || words->mode < 0 || words->mode >= int(ScrollingText::kMaxModes))
        return std::nullopt;
    u8string text = FormatStringID(STR_BANNER_TEXT_FORMAT, words->text.c_str());
    if (Config::Get().general.upperCaseBanners)
        text = String::toUpper(text);
    ScrollingSign sign{ words->mode, {} };
    int length = getStringWidth(text, FontStyle::tiny);
    if (length <= 0)
        return sign;
    // A hut shows its sign on every side, and the game starts the text again in each view.
    // Here the text runs once around the hut, so the sides join at the corners.
    int seen = kScrollRuns[words->mode].back().column + kScrollRuns[words->mode].back().length;
    int loop = 2 * seen, skipped = 0;
    float period = float(length);
    if (words->goesAround)
    {
        skipped = rotation * seen / 2;
        if (length <= loop)
            period = float(loop) / float(loop / length);
    }
    float start = -std::fmod(float(getGameState().currentTicks / 2 + skipped), period);
    auto fill = words->colour;
    FmtString pieces(text);
    for (; start < kMostColumns; start += period)
    {
        int column = int(std::lround(start));
        for (const auto& token : pieces)
        {
            if (FormatTokenIsColour(token.kind))
                fill = getTextColourMapping(FormatTokenToTextColour(token.kind)).fill;
            if (!token.IsLiteral())
                continue;
            for (auto codepoint : CodepointView(token.text))
            {
                int width = FontSpriteGetCodepointWidth(FontStyle::tiny, int32_t(codepoint));
                int glyph = FontSpriteGetCodepointOffset(int32_t(codepoint));
                if (column + width > 0 && column < kMostColumns && codepoint != ' ' && glyph >= 0)
                    sign.letters.push_back({ column, ImageId(kTextPictures + (uint32_t(glyph) << 8) + uint32_t(fill)) });
                column += width;
            }
        }
    }
    return sign;
}

std::optional<BlockLetter> blockLetter(const PaintStruct& ps, uint32_t image)
{
    static_assert(!kLetters.back().empty());
    auto* large = ps.Element == nullptr ? nullptr : ps.Element->asLargeScenery();
    auto* entry = large == nullptr ? nullptr : large->getEntry();
    if (entry == nullptr || entry->text == nullptr || !entry->flags.has(LargeSceneryFlag::is3DText) || image < entry->text_image)
        return std::nullopt;
    BlockLetter out{};
    out.vertical = entry->text->flags.has(LargeSceneryTextFlag::isVertical);
    uint32_t variants = out.vertical ? 2 : 4, glyph = (image - entry->text_image) / variants;
    if (glyph >= entry->text->num_images)
        return std::nullopt;
    out.halfLower = !out.vertical && (image - entry->text_image) % variants < 2;
    auto addRows = [&](std::string_view drawn) {
        while (!drawn.empty())
        {
            size_t end = std::min(drawn.find(' '), drawn.size());
            out.rows.push_back(drawn.substr(0, end));
            drawn.remove_prefix(std::min(end + 1, drawn.size()));
        }
    };
    out.above = 9;
    if (glyph < kLetters.size())
        addRows(kLetters[glyph]);
    else if (size_t marked = glyph - kLetters.size(); marked < kMarkedLetters.size())
    {
        addRows(kMarkedLetters[marked].mark);
        out.rows.push_back("");
        out.above += int(out.rows.size());
        addRows(kLetters[size_t(kMarkedLetters[marked].base - 'A' + 1)]);
    }
    else
        addRows(kSharpS);
    return out;
}
