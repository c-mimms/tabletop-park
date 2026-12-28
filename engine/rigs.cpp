#include "rigs.h"

#include "platform.h"
#include "signs.h"

#include <algorithm>
#include <fstream>
#include <mutex>
#include <openrct2/drawing/Drawing.h>
#include <openrct2/drawing/Drawing.Sprite.h>
#include <openrct2/drawing/G1Element.h>
#include <openrct2/object/Object.h>
#include <sstream>
#include <unordered_map>

RigLook gRigLook = RigLook::lit;

namespace
{
    constexpr uint32_t kRigPictures = kOwnPictures + (2u << 20), kSteps = 32;
    constexpr int kDrawn = kSteps - 1; // this step means the light of the original sprite
    constexpr int kParts = 4;              // of a shade: the light between two shades is spread over the pixels
    constexpr float kRelight = .3f;        // how much of the light still things change by, on top of what is painted
    int spread(int x, int y)
    {
        uint32_t mixed = (uint32_t(x) * 374761393u + uint32_t(y) * 668265263u) ^ 0x5bd1e995u;
        mixed = (mixed ^ (mixed >> 13)) * 1274126177u;
        return int((mixed >> 16) % kParts);
    }

    struct Texture
    {
        int width, height;
        std::vector<uint8_t> plain, drawn;
        int lit = -1; // plain still has the light of the original sprite, by this many steps
    };
    std::vector<Texture> textures; // the drawing thread reads these
    std::mutex guard;
    std::unordered_map<std::string, std::unique_ptr<Rig>> rigs;

    // Runs of pixels: how far on from the last one, how many (x), and how many shades to add (s).
    std::vector<uint8_t> gathered(const std::string& runs, const std::vector<uint8_t>& pool)
    {
        std::vector<uint8_t> out;
        long at = 0;
        for (const char* c = runs.c_str(); *c != 0;)
        {
            char* next;
            at += strtol(c, &next, 10);
            long length = *next == 'x' ? strtol(next + 1, &next, 10) : 1;
            long shift = *next == 's' ? strtol(next + 1, &next, 10) : 0;
            if (at < 0 || length < 1 || at + length > long(pool.size()) || (*next != ',' && *next != 0))
                return {};
            for (; length > 0; length--)
                out.push_back(uint8_t(pool[size_t(at++)] + shift));
            c = *next == ',' ? next + 1 : next;
        }
        return out;
    }

    uint8_t brighter(uint8_t index, int steps)
    {
        if (index < 10 || (index >= 226 && index < 243)) // not a run from dark to light
            return index;
        int start = index >= 243 ? 243 : 10 + (index - 10) / 12 * 12;
        int gain = (steps * std::min(index - start + 2, 5) + 2) / 5; // gaps and outlines stay dark
        return uint8_t(std::min(index + gain, start + 11));
    }

    uint8_t shifted(uint8_t index, int steps)
    {
        if (index < 10 || (index >= 226 && index < 243)) // not a run from dark to light
            return index;
        int start = index >= 243 ? 243 : 10 + (index - 10) / 12 * 12;
        return uint8_t(std::clamp(index + steps, start, start + 11));
    }

    std::unique_ptr<Rig> read(const OpenRCT2::Object& object)
    {
        std::ifstream file(gHome + "/rigs/" + std::string(object.GetIdentifier()) + ".txt");
        if (!file)
            return nullptr;
        auto rig = std::make_unique<Rig>();
        std::scoped_lock lock(guard);
        int firstTexture = int(textures.size());
        std::vector<uint8_t> pool;
        uint32_t check = 0;
        bool good = false;
        for (std::string line; std::getline(file, line);)
        {
            std::istringstream words(line);
            std::string word;
            words >> word;
            if (word == "from")
                for (std::string picture; words >> picture;)
                {
                    uint32_t index = uint32_t(std::stoul(picture.substr(1)));
                    if (index >= object.GetNumImages() || GfxGetG1Element(object.GetBaseImageId() + index) == nullptr)
                        break;
                    auto pixels = spritePixels(object.GetBaseImageId() + index).indices;
                    pool.insert(pool.end(), pixels.begin(), pixels.end());
                }
            else if (word == "check")
            {
                uint32_t wanted;
                good = bool(words >> wanted) && wanted == check;
            }
            else if (word == "piece")
            {
                auto& piece = rig->pieces.emplace_back();
                words >> piece.sequence;
                piece.moves = bool(words >> piece.x >> piece.y);
            }
            else if (word == "shows")
                for (std::string picture; words >> picture;)
                    rig->pieces.back().moments.try_emplace(picture, int(rig->pieces.back().moments.size()));
            else if (word == "replaces")
                for (std::string picture; words >> picture;)
                    rig->replaced.insert(picture);
            else if (word == "sun")
                words >> rig->sunX >> rig->sunY >> rig->sunZ >> rig->sunSteps;
            else if (word == "texture")
            {
                Texture t;
                std::string plain, drawn;
                words >> t.width >> t.height >> plain >> drawn;
                if (!(words >> t.lit))
                    t.lit = -1;
                t.plain = gathered(plain, pool), t.drawn = gathered(drawn, pool);
                for (auto* texels : { &t.plain, &t.drawn })
                {
                    texels->resize(size_t(t.width) * t.height);
                    for (uint8_t index : *texels)
                        check = check * 31 + index;
                }
                textures.push_back(std::move(t));
            }
            else if (word == "part")
                rig->pieces.back().parts.emplace_back();
            else if (word == "at")
            {
                auto& place = rig->pieces.back().parts.back().places.emplace_back();
                for (RigPose pose; words >> pose[0];)
                {
                    for (size_t i = 1; i < pose.size(); i++)
                        words >> pose[i];
                    place.push_back(pose);
                }
            }
            else if (word == "face")
            {
                RigFace face;
                std::string kind;
                size_t count;
                words >> face.texture >> kind >> count;
                face.texture += firstTexture;
                face.cutOut = kind == "c";
                face.corners.resize(count);
                for (auto& corner : face.corners)
                    for (auto& number : corner)
                        words >> number;
                rig->pieces.back().parts.back().faces.push_back(std::move(face));
            }
        }
        if (!good) // the player's game has other pictures
        {
            textures.resize(size_t(firstTexture));
            fprintf(stderr, "the textures of %s do not fit this copy of the game\n", std::string(object.GetIdentifier()).c_str());
            return nullptr;
        }
        return rig;
    }
}

const Rig* rigOf(const OpenRCT2::Object& object)
{
    auto [found, isNew] = rigs.try_emplace(std::string(object.GetIdentifier()));
    if (isNew)
        found->second = read(object);
    return found->second.get();
}

uint32_t rigPicture(int texture, float steps)
{
    return kRigPictures + uint32_t(texture) * kSteps + uint32_t(gRigLook == RigLook::drawn ? kDrawn : std::clamp(int(std::lround(steps * kParts)), 0, kDrawn - 1));
}

bool isRigPicture(uint32_t image)
{
    return image >= kRigPictures && image != kImageIndexUndefined;
}

std::optional<SpritePixels> rigPixels(uint32_t image)
{
    if (!isRigPicture(image))
        return std::nullopt;
    std::scoped_lock lock(guard);
    auto& texture = textures[(image - kRigPictures) / kSteps];
    int steps = int((image - kRigPictures) % kSteps);
    SpritePixels out{ texture.width, texture.height, steps == kDrawn ? texture.drawn : texture.plain };
    if (steps != kDrawn && texture.lit >= 0)
        for (auto& index : out.indices)
            index = shifted(index, int(std::lround((float(steps) / kParts - texture.lit) * kRelight)));
    else if (steps != kDrawn)
        for (int i = 0; i < int(out.indices.size()); i++)
            out.indices[i] = brighter(out.indices[i], (steps + spread(i % texture.width, i / texture.width)) / kParts);
    return out;
}
