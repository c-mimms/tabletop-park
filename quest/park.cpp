#include "park.h"

#include "pick.h"
#include "platform.h"
#include "scene.h"
#include "sound.h"

#include <algorithm>
#include <bit>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <map>
#include <set>
#include <openrct2/Context.h>
#include <openrct2/Date.h>
#include <openrct2/Game.h>
#include <openrct2/GameState.h>
#include <openrct2/OpenRCT2.h>
#include <openrct2/PlatformEnvironment.h>
#include <openrct2/core/BackgroundWorker.hpp>
#include <openrct2/drawing/NewDrawing.h>
#include <openrct2/drawing/Palette.h>
#include <openrct2/entity/EntityList.h>
#include <openrct2/entity/Guest.h>
#include <openrct2/entity/Staff.h>
#include <openrct2/paint/Paint.h>
#include <openrct2/ride/Vehicle.h>
#include <openrct2/world/MapSelection.h>
#include <openrct2/world/Map.h>
#include <openrct2/world/tile_element/Slope.h>
#include <openrct2/world/tile_element/SurfaceElement.h>
#include <openrct2/interface/Viewport.h>
#include <unordered_map>

using namespace OpenRCT2;
using namespace OpenRCT2::Drawing;

using Clock = std::chrono::steady_clock;

namespace
{
    constexpr int kGutter = 1 << (kAtlasLevels - 2); // half a pixel of the smallest level, so neighbours never blend in
    constexpr int kGrid = 1 << (kAtlasLevels - 1);
    constexpr size_t kMostWaiting = 1000;
    constexpr int kWideEnough = 1024; // for a row of pictures to be sent before the rest of its scene
    constexpr auto kTick = std::chrono::milliseconds(25);

    double since(Clock::time_point t)
    {
        return std::chrono::duration<double, std::milli>(Clock::now() - t).count();
    }

    struct Colour4
    {
        float r, g, b, a; // linear, multiplied by a
    };

    float toLinear(uint8_t c)
    {
        static const auto table = [] {
            std::array<float, 256> t;
            for (int i = 0; i < 256; i++)
            {
                float s = i / 255.f;
                t[i] = s <= .04045f ? s / 12.92f : std::pow((s + .055f) / 1.055f, 2.4f);
            }
            return t;
        }();
        return table[c];
    }

    uint32_t toSrgb(float l)
    {
        static const auto table = [] {
            std::array<uint8_t, 4097> t;
            for (int i = 0; i <= 4096; i++)
            {
                float v = i / 4096.f;
                t[i] = uint8_t(std::lround(255 * (v <= .0031308f ? v * 12.92f : 1.055f * std::pow(v, 1 / 2.4f) - .055f)));
            }
            return t;
        }();
        return table[int(std::clamp(l, 0.f, 1.f) * 4096 + .5f)];
    }

    uint32_t pack(Colour4 c)
    {
        return toSrgb(c.r) | toSrgb(c.g) << 8 | toSrgb(c.b) << 16 | uint32_t(std::clamp(c.a, 0.f, 1.f) * 255 + .5f) << 24;
    }

    Colour4 paletteColour(uint8_t index)
    {
        auto& c = gPalette[index];
        return { toLinear(c.red), toLinear(c.green), toLinear(c.blue), 1 };
    }

    // The game tints by swapping palette entries. The closest layer of colour that does the same to every entry.
    Colour4 tint(const uint8_t map[256])
    {
        constexpr int first = 10, last = 245;
        float n = last - first + 1, spread = 0, together = 0, from[3] = {}, to[3] = {};
        auto channels = [](uint8_t i) {
            auto c = paletteColour(i);
            return std::array{ c.r, c.g, c.b };
        };
        for (int i = first; i <= last; i++)
            for (int k = 0; k < 3; k++)
                from[k] += channels(uint8_t(i))[k] / n, to[k] += channels(map[i])[k] / n;
        for (int i = first; i <= last; i++)
            for (int k = 0; k < 3; k++)
            {
                float d = channels(uint8_t(i))[k] - from[k];
                spread += d * d, together += d * (channels(map[i])[k] - to[k]);
            }
        float kept = std::clamp(together / spread, 0.f, 1.f);
        auto left = [&](int k) { return std::clamp(to[k] - kept * from[k], 0.f, 1.f); };
        return { left(0), left(1), left(2), 1 - kept };
    }

    uint8_t closest(int r, int g, int b)
    {
        auto distance = [&](int i) {
            auto& c = gPalette[i];
            return (c.red - r) * (c.red - r) + (c.green - g) * (c.green - g) + (c.blue - b) * (c.blue - b);
        };
        int best = 10;
        for (int i = 11; i < 246; i++)
            if (distance(i) < distance(best))
                best = i;
        return uint8_t(best);
    }

    int roundUp(int n)
    {
        return (n + kGrid - 1) & ~(kGrid - 1);
    }
}

struct LivePark::Book
{
    struct Key
    {
        uint64_t image;
        Surface surface;
        bool operator==(const Key&) const = default;
    };
    struct Hash
    {
        size_t operator()(const Key& k) const { return (k.image * 0x9E3779B97F4A7C15ull) >> 20 ^ size_t(k.surface); }
    };

    LivePark& park;
    std::unordered_map<Key, Place, Hash> places;
    std::vector<Shelf> shelves;
    struct Found
    {
        Key key{};
        Place place;
    };
    std::vector<Found> latest = std::vector<Found>(4096); // spares most of the slow searches in PLACES
    int layers = 0, top = kAtlasSize;
    bool full = false;

    void startAgain()
    {
        places.clear(), shelves.clear(), std::fill(latest.begin(), latest.end(), Found{});
        layers = 0, top = kAtlasSize, full = false;
    }

    Shelf* room(int width, int height)
    {
        Shelf* best = nullptr;
        for (auto& s : shelves)
            if (s.height >= height && s.height <= height * 3 / 2 + kGrid && s.used + width <= kAtlasSize
                && (best == nullptr || s.height < best->height))
                best = &s;
        if (best == nullptr)
        {
            if (top + height > kAtlasSize)
            {
                if (layers == park.region.layers)
                    return nullptr;
                layers++, top = 0;
            }
            shelves.push_back({ layers - 1, top, height, 0, {} });
            top += height;
            best = &shelves.back();
        }
        return best;
    }

    void sendRow(Shelf& shelf)
    {
        if (shelf.waiting.empty())
            return;
        auto& first = shelf.waiting.front();
        Update u{ Update::picture };
        u.image = { first.layer, first.x, first.y, shelf.used - first.x, shelf.height, {} };
        for (size_t level = 0; level < kAtlasLevels; level++)
        {
            size_t across = size_t(u.image.width >> level);
            auto& out = u.image.levels[level];
            out.resize(across * size_t(shelf.height >> level));
            for (auto& p : shelf.waiting)
            {
                size_t width = size_t(p.width >> level), left = size_t((p.x - first.x) >> level);
                for (size_t y = 0; y < size_t(p.height >> level); y++)
                    std::copy_n(p.levels[level].begin() + ptrdiff_t(y * width), width, out.begin() + ptrdiff_t(y * across + left));
            }
        }
        shelf.waiting.clear();
        park.send(std::move(u));
    }

    void sendRows()
    {
        for (auto& shelf : shelves)
            sendRow(shelf);
    }

    Place put(int width, int height, std::vector<Colour4> pixels)
    {
        Shelf* shelf = room(width, height);
        if (shelf == nullptr)
            return {};
        Place place{ shelf->layer, shelf->used, shelf->y };
        shelf->used += width;
        Picture& image = shelf->waiting.emplace_back(Picture{ place.layer, place.x, place.y, width, height, {} });
        for (int level = 0; level < kAtlasLevels; level++)
        {
            auto& out = image.levels[level];
            out.resize(pixels.size());
            std::transform(pixels.begin(), pixels.end(), out.begin(), pack);
            if (level == kAtlasLevels - 1)
                break;
            std::vector<Colour4> half(pixels.size() / 4);
            for (int y = 0; y < height / 2; y++)
                for (int x = 0; x < width / 2; x++)
                {
                    Colour4 sum{};
                    for (int k = 0; k < 4; k++)
                    {
                        auto& p = pixels[size_t(y * 2 + k / 2) * width + x * 2 + k % 2];
                        sum.r += p.r / 4, sum.g += p.g / 4, sum.b += p.b / 4, sum.a += p.a / 4;
                    }
                    half[size_t(y) * (width / 2) + x] = sum;
                }
            pixels = std::move(half);
            width /= 2, height /= 2;
        }
        if (shelf->used - shelf->waiting.front().x >= kWideEnough)
            sendRow(*shelf);
        return place;
    }

    static void fillGaps(std::vector<Colour4>& pixels, int width, int height)
    {
        std::vector<int> edge, next;
        for (int i = 0; i < width * height; i++)
            if (pixels[i].a > 0)
                edge.push_back(i);
        while (!edge.empty())
        {
            next.clear();
            for (int i : edge)
            {
                int x = i % width, y = i / width;
                auto spread = [&](int j) {
                    if (pixels[j].a == 0)
                        pixels[j] = pixels[i], next.push_back(j);
                };
                if (x > 0)
                    spread(i - 1);
                if (x + 1 < width)
                    spread(i + 1);
                if (y > 0)
                    spread(i - width);
                if (y + 1 < height)
                    spread(i + width);
            }
            edge.swap(next);
        }
    }

    Place find(ImageId image, Surface surface)
    {
        if (surface == Surface::faint)
            surface = Surface::cutOut; // the same picture, drawn another way
        Key key{ std::bit_cast<uint64_t>(image), surface };
        auto& quick = latest[(Hash{}(key) >> 24) % latest.size()];
        if (quick.place.layer >= 0 && quick.key == key)
            return quick.place;
        if (auto found = places.find(key); found != places.end())
            return quick = { key, found->second }, found->second;
        auto sprite = spritePixels(image.GetIndex());
        int width = roundUp(sprite.width + 2 * kGutter), height = roundUp(sprite.height + 2 * kGutter);
        if (width > kAtlasSize || height > kAtlasSize)
            return places[key] = {};
        uint8_t colours[256];
        recolour(image, colours);
        Colour4 layer = surface == Surface::transparent ? tint(colours) : Colour4{};
        std::vector<Colour4> pixels(size_t(width) * height);
        for (int y = 0; y < sprite.height; y++)
            for (int x = 0; x < sprite.width; x++)
                if (uint8_t index = sprite.indices[size_t(y) * sprite.width + x]; index != 0 && colours[index] != 0)
                    pixels[size_t(y + kGutter) * width + x + kGutter] = surface == Surface::transparent
                        ? layer
                        : paletteColour(colours[index]);
        if (surface == Surface::solid)
            fillGaps(pixels, width, height);
        Place place = put(width, height, std::move(pixels));
        if (place.layer < 0)
        {
            full = true;
            return {};
        }
        return places[key] = { place.layer, place.x + kGutter, place.y + kGutter };
    }

    Place plain(uint8_t index)
    {
        Place place = put(kGrid, kGrid, std::vector<Colour4>(kGrid * kGrid, paletteColour(index)));
        return { place.layer, place.x + kGrid / 2, place.y + kGrid / 2 };
    }

    // ROTATION is the one that the scene was painted from, or -1 for a scene that shows whole.
    Mesh mesh(const Scene& scene, int rotation, bool always)
    {
        Mesh out;
        if (rotation < 0)
            out.vertices.reserve(scene.corners.size());
        for (auto& face : scene.faces)
        {
            if (rotation >= 0 && face.always != always)
                continue;
            Place place = find(face.image, face.surface);
            if (place.layer < 0)
                continue;
            auto base = uint32_t(out.vertices.size());
            for (int i = 0; i < face.count; i++)
            {
                auto& c = scene.corners[face.first + i];
                auto fixed = [](float origin, float at) { return uint16_t(int((origin + at) * kUvSteps + .5f)); };
                auto turning = [](float at) { return int16_t(std::lround(std::clamp(at, -500.f, 500.f) * kTurnSteps)); };
                Vertex v{ c.x, c.y, c.z, fixed(place.x, c.u), fixed(place.y, c.v), uint16_t(place.layer),
                          uint16_t(face.always || rotation < 0 ? 0 : 1 + rotation) };
                if (face.turns)
                    v.x = face.anchorX, v.y = face.anchorY, v.side = turning(c.side), v.ahead = turning(c.ahead);
                v.tileX = uint16_t(face.tileX), v.tileY = uint16_t(face.tileY);
                out.vertices.push_back(v);
            }
            auto& list = out.triangles[int(face.surface)];
            for (uint32_t i = 2; i < face.count; i++)
                list.insert(list.end(), { base, base + i - 1, base + i });
        }
        return out;
    }

    // The block of land is cut out of a bigger map, so its four sides need closing.
    Mesh sides(const Region& r, float bottom)
    {
        Mesh out;
        Place light = plain(closest(112, 82, 52)), dark = plain(closest(84, 60, 38));
        auto side = [&](int tileX, int tileY, int ax, int ay, int bx, int by, Place colour) {
            auto* land = MapGetSurfaceElementAt(TileCoordsXY{ tileX, tileY });
            if (land == nullptr || isCutAway(tileX, tileY, land->getBaseZ()))
                return;
            auto z = GetSlopeCornerHeights(land->getBaseZ(), land->getSlope());
            auto height = [&](int cx, int cy) { return float(cx ? (cy ? z.north : z.east) : (cy ? z.west : z.south)); };
            auto base = uint32_t(out.vertices.size());
            auto add = [&](int cx, int cy, float h) {
                out.vertices.push_back({ float((tileX + cx) * 32), float((tileY + cy) * 32), h, uint16_t(colour.x * kUvSteps),
                                         uint16_t(colour.y * kUvSteps), uint16_t(colour.layer), 0 });
            };
            add(ax, ay, height(ax, ay)), add(bx, by, height(bx, by)), add(bx, by, bottom), add(ax, ay, bottom);
            auto& list = out.triangles[PASS_SOLID];
            list.insert(list.end(), { base, base + 1, base + 2, base, base + 2, base + 3 });
        };
        int x1 = r.x + r.size - 1, y1 = r.y + r.size - 1;
        for (int i = 0; i < r.size; i++)
        {
            side(r.x, r.y + i, 0, 0, 0, 1, light), side(x1, r.y + i, 1, 0, 1, 1, light);
            side(r.x + i, r.y, 0, 0, 1, 0, dark), side(r.x + i, y1, 0, 1, 1, 1, dark);
        }
        return out;
    }
};

void LivePark::start(std::string homeFolder, std::string parkFile, Region wantedRegion, bool wantedResume)
{
    resume = wantedResume;
    home = std::move(homeFolder), file = std::move(parkFile), region = wantedRegion;
    cornerX = region.x, cornerY = region.y, sizeShown = region.size;
    thread = std::thread([this] {
        try
        {
            run();
        }
        catch (const std::exception& e)
        {
            std::lock_guard hold(lock);
            trouble = e.what();
        }
    });
}

void LivePark::stop()
{
    ending = true;
    room.notify_all();
    if (thread.joinable())
        thread.join();
}

void LivePark::send(Update&& update)
{
    std::unique_lock hold(lock);
    room.wait(hold, [&] { return updates.size() < kMostWaiting || ending; });
    updates.push_back(std::move(update));
}

bool LivePark::take(Update& out)
{
    std::lock_guard hold(lock);
    if (updates.empty())
        return false;
    out = std::move(updates.front());
    updates.pop_front();
    room.notify_all();
    return true;
}

// A press is never dropped: only a pointer with the same buttons down replaces the one before it.
void LivePark::point(const Pointer& p)
{
    std::lock_guard hold(pointing);
    if (!pointers.empty() && pointers.back().left == p.left && pointers.back().right == p.right)
    {
        auto last = pointers.back();
        pointers.back() = p;
        pointers.back().wheel += last.wheel, pointers.back().rotatePiece |= last.rotatePiece;
    }
    else
        pointers.push_back(p);
}

void LivePark::showMenu(std::vector<MenuRow> rows)
{
    std::lock_guard hold(pointing);
    menu = std::move(rows);
}

std::vector<Panel> LivePark::panels()
{
    std::lock_guard hold(pointing);
    return shown;
}

void LivePark::centreOnEntrance()
{
    auto& state = getGameState();
    int x = state.mapSize.x / 2, y = state.mapSize.y / 2;
    if (!state.park.entrances.empty())
        x = state.park.entrances[0].x / 32, y = state.park.entrances[0].y / 32;
    centreOn(x, y);
}

void LivePark::centreOn(int x, int y)
{
    auto& state = getGameState();
    int size = std::min(region.size, std::max(state.mapSize.x, state.mapSize.y) - 4); // the outermost tiles are the game's black cliff
    sizeShown = size;
    cornerX = std::clamp(x - size / 2, 2, std::max(2, state.mapSize.x - 2 - size));
    cornerY = std::clamp(y - size / 2, 2, std::max(2, state.mapSize.y - 2 - size));
}

Timing LivePark::timing()
{
    std::lock_guard hold(lock);
    Timing t = times;
    times = { .layers = t.layers, .pictures = t.pictures };
    if (t.ticks > 0)
        t.tick /= t.ticks, t.moving /= t.ticks, t.fixed /= t.ticks, t.game /= t.ticks;
    return t;
}

std::string LivePark::problem()
{
    std::lock_guard hold(lock);
    return trouble;
}

void LivePark::run()
{
    gHome = home;
    gOpenRCT2Headless = true;
    useDiscs();
    auto context = Interface::createContext();
    if (!startEngine(*context))
        throw std::runtime_error("the engine did not start");
    DrawingEngineInit();
    DrawingEngineResize();
    if (!goOn() && !context->LoadParkFromFile(file))
        throw std::runtime_error("the park did not load");
    gLegacyScene = LegacyScene::playing;
    gOpenRCT2Headless = false;
    soundReady();
    UpdatePaletteEffects();
    live();
}

void LivePark::save()
{
    if (gLegacyScene != LegacyScene::playing)
        return;
    GameAutosave();
    auto folder = std::filesystem::path(GetContext()->GetPlatformEnvironment().GetDirectoryPath(DirBase::user, DirId::saves)) / "autosave";
    std::error_code bad;
    std::string newest;
    for (auto& f : std::filesystem::directory_iterator(folder, bad))
        if (f.path().extension() == ".park")
            newest = std::max(newest, f.path().string());
    if (!newest.empty())
        saved = newest, remember();
}

void LivePark::remember()
{
    if (!saved.empty())
        std::ofstream(home + "/resume.txt") << saved << "\n" << cornerX << " " << cornerY << "\n";
}

// The note is taken away until the park has run for a while, so a park that crashes is opened only once.
bool LivePark::goOn()
{
    std::string name = home + "/resume.txt", path;
    int x = 0, y = 0;
    std::ifstream in(name);
    bool noted = resume && std::getline(in, path) && in >> x >> y;
    in.close();
    std::remove(name.c_str());
    if (!noted)
        return false;
    try
    {
        if (!GetContext()->LoadParkFromFile(path))
            return false;
    }
    catch (const std::exception& e)
    {
        printf("could not go on with %s: %s\n", path.c_str(), e.what());
        return false;
    }
    saved = path, cornerX = x, cornerY = y;
    return true;
}

void LivePark::live()
{
    Book book{ *this };
    const int side = across(), count = side * side;
    Region r = where();
    int endX = 0, endY = 0;
    auto tiles = [&](int chunk, auto each) {
        int x0 = r.x + chunk % side * kChunk, y0 = r.y + chunk / side * kChunk;
        for (int y = y0; y < std::min(y0 + kChunk, endY); y++)
            for (int x = x0; x < std::min(x0 + kChunk, endX); x++)
                each(x, y);
    };
    auto measure = [&] {
        r = where();
        auto mapSize = getGameState().mapSize;
        endX = std::min(r.x + r.size, mapSize.x - 1), endY = std::min(r.y + r.size, mapSize.y - 1);
        float lowest = 1e9f;
        for (int c = 0; c < count; c++)
            tiles(c, [&](int x, int y) {
                if (auto* land = MapGetSurfaceElementAt(TileCoordsXY{ x, y }))
                    lowest = std::min(lowest, float(land->getBaseZ()));
            });
        ground = lowest - 24;
    };
    centreOn(cornerX + region.size / 2, cornerY + region.size / 2);
    measure();

    std::vector<Update> held; // while the whole park is built, so that its pictures go first and in long rows
    bool holding = false;
    auto post = [&](Update&& u) {
        if (holding)
            return held.push_back(std::move(u));
        book.sendRows();
        send(std::move(u));
    };
    std::vector<std::array<uint64_t, 8>> sent(count);
    Scene scene;
    auto refresh = [&](int chunk, int rotation) {
        scene.clear();
        tiles(chunk, [&](int x, int y) {
            addTile(scene, x, y, rotation);
        });
        uint64_t hashes[2] = { 1469598103934665603ull, 1469598103934665603ull };
        for (auto& f : scene.faces)
        {
            auto mix = [&hash = hashes[f.always]](uint64_t v) { hash = (hash ^ v) * 1099511628211ull, hash ^= hash >> 32; };
            mix(std::bit_cast<uint64_t>(f.image));
            mix(uint64_t(uint16_t(f.tileX)) << 32 | uint64_t(uint16_t(f.tileY)) << 16 | uint64_t(f.count) << 8 | uint64_t(f.surface) << 2
                | uint64_t(f.turns));
            for (uint32_t i = f.first; i < f.first + f.count; i++)
            {
                auto& c = scene.corners[i];
                mix(uint64_t(std::bit_cast<uint32_t>(c.x)) << 32 | std::bit_cast<uint32_t>(c.y));
                mix(uint64_t(std::bit_cast<uint32_t>(c.z)) << 32 | uint32_t(c.u * kUvSteps) << 16 | uint16_t(c.v * kUvSteps));
            }
        }
        int changed = 0;
        for (bool always : { false, true })
        {
            auto& before = sent[chunk][rotation + 4 * always];
            if (hashes[always] == before)
                continue;
            before = hashes[always], changed++;
            Update u{ Update::fixed, chunk, rotation, always };
            u.mesh = book.mesh(scene, rotation, always);
            post(std::move(u));
        }
        return changed;
    };

    uint64_t cutSent = 0;
    struct View
    {
        uint32_t flags = 0;
        int height = 0, x0 = 0, y0 = 0, x1 = 0, y1 = 0; // of the cut-away view
        bool operator==(const View&) const = default;
    } view;
    auto cutSides = [&] {
        Update cut{ Update::fixed, count, 0 };
        ViewportFlags flags;
        flags.holder = view.flags;
        if (!flags.hasAny(ViewportFlag::undergroundInside, ViewportFlag::hideBase))
            cut.mesh = book.sides(r, ground);
        uint64_t hash = 1469598103934665603ull;
        for (auto& v : cut.mesh.vertices)
            hash = (hash ^ std::bit_cast<uint32_t>(v.x) ^ uint64_t(std::bit_cast<uint32_t>(v.y)) << 20 ^ uint64_t(std::bit_cast<uint32_t>(v.z)) << 32)
                * 1099511628211ull;
        if (hash != cutSent)
            cutSent = hash, post(std::move(cut));
    };
    auto everything = [&](bool together) { // to change in one go, or else from nothing
        for (auto& chunk : sent)
            if (!together)
                chunk.fill(0);
        if (!together)
            cutSent = 0;
        holding = true;
        cutSides();
        for (int c = 0; c < count; c++)
            for (int rotation = 0; rotation < 4 && !ending; rotation++)
                refresh(c, rotation);
        holding = false;
        book.sendRows();
        for (auto& u : held)
            u.together = together, send(std::move(u));
        held.clear();
        if (together)
            send({ Update::showTogether });
    };
    everything(false);
    ready = true;

    Interface game;
    game.open();
    Pick pick = [&](const Pointer& p, Reach reach) {
        return pickPark(
            p, { r.x, r.y, endX, endY }, [&](int x, int y) { return rotationAt(x, y); },
            reach);
    };
    Pointer pointer;
    std::deque<Pointer> asked;
    int pointed = -1;                 // the chunk under the pointer
    std::map<int, int> stale;         // chunks that the pointer or a highlight left or came to, and how often to refresh each
    std::set<int> marked;             // chunks under the game's highlight
    constexpr int kTimesStale = 2;
    uint32_t lastTicks = getGameState().currentTicks;
    auto lastSize = getGameState().mapSize;
    int count40 = 0;
    struct Mover
    {
        EntityId id;
        EntityType type;
        CoordsXYZ from, to;
    };
    std::vector<Mover> movers;
    double movingTime = 0;
    auto noteMovers = [&] {
        movers.clear();
        auto note = [&](EntityBase* e) {
            auto at = e->getLocation();
            if (at.x >= r.x * 32 && at.x < endX * 32 && at.y >= r.y * 32 && at.y < endY * 32)
                movers.push_back({ e->id, e->type, at, at });
        };
        for (auto* e : EntityList<Guest>())
            note(e);
        for (auto* e : EntityList<Staff>())
            note(e);
        for (auto* e : EntityList<Vehicle>())
            note(e);
    };
    auto keepMoved = [&] {
        std::erase_if(movers, [](Mover& m) {
            auto* e = getGameState().entities.tryGetEntity(m.id);
            if (e == nullptr || e->type != m.type)
                return true;
            m.to = e->getLocation();
            return m.to == m.from || std::abs(m.to.x - m.from.x) > 32 || std::abs(m.to.y - m.from.y) > 32
                || std::abs(m.to.z - m.from.z) > 32;
        });
    };
    auto sendMoving = [&](bool halfway) {
        auto place = [&](bool half) {
            for (auto& m : movers)
                if (auto* e = getGameState().entities.tryGetEntity(m.id); e != nullptr && e->type == m.type)
                    e->moveTo(half ? CoordsXYZ{ (m.from.x + m.to.x) / 2, (m.from.y + m.to.y) / 2, (m.from.z + m.to.z) / 2 } : m.to);
        };
        if (halfway)
            place(true);
        scene.clear();
        const float eye[2] = { eyeX, eyeY };
        for (int c = 0; c < count; c++)
            tiles(c, [&](int x, int y) { addEntities(scene, x, y, rotationAt(x, y), eye); });
        if (halfway)
            place(false);
        Update u{ Update::moving };
        u.mesh = book.mesh(scene, -1, false);
        post(std::move(u));
    };
    auto play = [&] {
        gCurrentRealTimeTicks++;
        gCurrentDeltaTime = uint16_t(kGameUpdateTimeMS * 1000);
        if (GameIsNotPaused())
            gPaletteEffectFrame += gCurrentDeltaTime;
        DateUpdateRealTimeOfDay();
        game.play({ earX, earY, earDistance, rotationAt(int(earX / 32), int(earY / 32)) });
        game.tick();
        GetContext()->GetBackgroundWorker().dispatchCompleted();
    };
    struct Selection
    {
        int flags = 0, type = 0, x0 = 0, y0 = 0, x1 = 0, y1 = 0;
        std::vector<CoordsXY> tiles;
        bool operator==(const Selection&) const = default;
    } selection;
    auto noteMarked = [&] {
        Selection now{ gMapSelectFlags.holder,  int(gMapSelectType),     gMapSelectPositionA.x, gMapSelectPositionA.y,
                       gMapSelectPositionB.x, gMapSelectPositionB.y, MapSelection::getSelectedTiles() };
        if (now == selection)
            return;
        selection = std::move(now);
        for (int c : marked)
            stale[c] = kTimesStale;
        marked.clear();
        auto chunkOf = [&](int x, int y) { return (y - r.y) / kChunk * side + (x - r.x) / kChunk; };
        auto within = [&](int x, int y) { return x >= r.x && y >= r.y && x < endX && y < endY; };
        if (gMapSelectFlags.has(MapSelectFlag::enable))
            for (int c = 0; c < count; c++)
            {
                int x = r.x + c % side * kChunk, y = r.y + c / side * kChunk;
                if (x * 32 <= selection.x1 && (x + kChunk) * 32 > selection.x0 && y * 32 <= selection.y1 && (y + kChunk) * 32 > selection.y0)
                    marked.insert(c);
            }
        if (gMapSelectFlags.has(MapSelectFlag::enableConstruct))
            for (auto& tile : selection.tiles)
                if (within(tile.x / 32, tile.y / 32))
                    marked.insert(chunkOf(tile.x / 32, tile.y / 32));
        for (int c : marked)
            stale[c] = kTimesStale;
    };
    std::vector<MenuRow> menuNow;
    auto windows = [&] {
        if (closeWindows.exchange(false))
            game.closeWindows();
        {
            std::lock_guard hold(pointing);
            asked.swap(pointers);
            menuNow = menu;
        }
        pointer.wheel = 0, pointer.rotatePiece = false;
        if (asked.empty())
            asked.push_back(pointer);
        for (; !asked.empty(); asked.pop_front())
            pointer = asked.front(), game.use(pointer, pick);
        auto& hit = game.hit();
        hitDistance = pointer.over == Pointer::park && hit.found ? hit.distance : -1;
        if (hit.found)
            if (int c = (hit.tileY - r.y) / kChunk * side + (hit.tileX - r.x) / kChunk; c != pointed)
            {
                if (pointed >= 0)
                    stale[pointed] = kTimesStale;
                pointed = c;
            }
        noteMarked();
        auto now = game.draw(count40, menuNow);
        std::lock_guard hold(pointing);
        shown = std::move(now);
    };
    auto anotherPark = [&] {
        auto& state = getGameState();
        bool changed = state.currentTicks < lastTicks || state.currentTicks > lastTicks + 1000 || state.mapSize != lastSize;
        lastTicks = state.currentTicks, lastSize = state.mapSize;
        return changed;
    };

    auto next = Clock::now();
    bool played = false;
    int lastStale = -1;
    constexpr double kBusy = 20; // milliseconds of a tick's 25 after which the park is not refreshed any further
    for (int turn = 0; !ending;)
    {
        if (!running)
        {
            soundPlay(false);
            if (played)
                save(), played = false;
            std::this_thread::sleep_for(std::chrono::milliseconds(20));
            next = Clock::now();
            continue;
        }
        played = true;
        soundPlay(true);
        auto begin = Clock::now();
        noteMovers();
        play();
        double tick = since(begin);
        auto from = Clock::now();
        try
        {
            windows();
        }
        catch (const std::exception& e)
        {
            printf("a window failed: %s\n", e.what());
        }
        keepMoved();
        if (gLegacyScene == LegacyScene::titleSequence)
        {
            GetContext()->LoadParkFromFile(file);
            gLegacyScene = LegacyScene::playing;
            game.open();
        }
        bool newView = false;
        if (View now{ game.view(), gClipHeight, gClipSelectionA.x, gClipSelectionA.y, gClipSelectionB.x, gClipSelectionB.y }; now != view)
        {
            ViewportFlags flags;
            flags.holder = now.flags;
            newView = now.flags != view.flags || flags.has(ViewportFlag::clipView);
            view = now;
            setView(view.flags);
        }
        if (anotherPark())
        {
            movers.clear();
            forgetPictures();
            book.startAgain();
            printf("another park: %d by %d tiles\n", lastSize.x, lastSize.y);
            centreOnEntrance();
            measure();
            everything(false);
        }
        else if (int x, y; game.sentTo(x, y))
        {
            sentTo = x + y * 1024;
            auto before = where();
            centreOn(x, y);
            if (where().x != before.x || where().y != before.y)
            {
                measure();
                everything(true);
            }
        }
        else if (newView)
            everything(true);
        else if (count40++ % 40 == 0)
            measure(), cutSides();
        if (count40 == 400)
            remember();
        double gameTime = since(from);

        from = Clock::now();
        bool twice = movingTime < 3; // a whole map takes too long to send twice in a tick
        sendMoving(twice);
        double moving = since(from), sentFirst = since(begin);
        movingTime = movingTime * 0.9 + moving * 0.1;

        from = Clock::now();
        int changed = 0;
        auto whole = [&](int c) {
            for (int rotation = 0; rotation < 4; rotation++)
                changed += refresh(c, rotation);
        };
        if (pointed >= 0 && pointed < count)
            whole(pointed);
        // At least one a tick, and the rest as far as there is time. The last one done waits behind the others.
        for (bool first = true; !stale.empty() && (first || since(begin) < kBusy); first = false)
        {
            auto one = stale.upper_bound(lastStale);
            if (one == stale.end())
                one = stale.begin();
            lastStale = one->first;
            if (lastStale != pointed && lastStale < count)
                whole(lastStale);
            if (--one->second == 0)
                stale.erase(one);
        }
        bool sentSecond = !twice;
        double secondTime = 0;
        auto second = [&] {
            if (sentSecond || since(begin) < sentFirst + 12.5)
                return;
            auto start = Clock::now();
            sendMoving(false);
            secondTime = since(start);
            sentSecond = true;
        };
        // Rides move in the rotations that show. The rest of what they hold changes seldom, so it takes its turn on every fourth round.
        for (int done = 0; done < count * 4 && (done < 2 || since(begin) < kBusy); done++, turn = (turn + 1) % (count * 16))
        {
            int c = turn / 4 % count, rotation = turn % 4;
            if (rotationsOf(c) >> rotation & 1 || turn / (count * 4) == rotation)
                second(), changed += refresh(c, rotation);
        }
        if (!sentSecond && since(begin) < sentFirst + 12.5)
            std::this_thread::sleep_for(std::chrono::duration<double, std::milli>(sentFirst + 12.5 - since(begin)));
        second();
        double fixed = since(from) - secondTime;
        moving += secondTime;
        if (book.full)
        {
            book.startAgain();
            everything(false);
            std::lock_guard hold(lock);
            times.restarts++;
        }

        next += kTick;
        bool late = Clock::now() > next;
        {
            std::lock_guard hold(lock);
            times.tick += tick, times.moving += moving, times.fixed += fixed, times.game += gameTime;
            times.slowest = std::max(times.slowest, since(begin));
            times.ticks++, times.late += late, times.chunksSent += changed;
            times.layers = book.layers, times.pictures = int(book.places.size());
        }
        if (late)
            next = std::max(next, Clock::now() - 4 * kTick);
        else
            std::this_thread::sleep_until(next);
    }
}
