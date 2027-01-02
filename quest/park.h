// The live park: runs the game on its own thread and turns it into meshes and pictures for the graphics chip.
#pragma once

#include "ui.h"

#include <array>
#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <deque>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

constexpr int kAtlasSize = 2048;
constexpr int kAtlasLevels = 4;
constexpr int kTurnSteps = 64;
constexpr int kUvSteps = 16; // steps to a pixel in Vertex's u and v

struct Vertex
{
    float x, y, z; // game units
    uint16_t u, v, layer;
    uint16_t only; // 1 + the rotation it belongs to, or 0 to show it always
    int16_t side = 0, ahead = 0; // from x and y, towards the viewer's right and the viewer: steps of 1 / kTurnSteps
    uint16_t tileX = 0, tileY = 0; // which rotation shows depends on where the viewer is from here
};

enum
{
    PASS_SOLID,
    PASS_CUT_OUT,
    PASS_TRANSPARENT,
    PASS_FAINT,
    PASSES
};

struct Mesh
{
    std::vector<Vertex> vertices;
    std::array<std::vector<uint32_t>, PASSES> triangles;
};

constexpr float kFaint = .35f; // how much a see-through ride or tree covers what is behind

// A square of the atlas, each level half the size of the one before. Colours are sRGB, already multiplied by alpha.
struct Picture
{
    int layer, x, y, width, height;
    std::array<std::vector<uint32_t>, kAtlasLevels> levels;
};

struct Update
{
    enum Kind : uint8_t
    {
        picture,
        fixed,
        moving,
        showTogether // the fixed ones since the last time that were marked so
    } kind;
    int chunk = 0, rotation = 0;
    bool always = false; // the part that shows from everywhere, sent apart because it seldom changes
    bool together = false; // kept back until showTogether
    Picture image;
    Mesh mesh;
};

struct Region
{
    int x = 1, y = 1, size = 254; // tiles, or the whole map when that is smaller
    int layers = 24;              // the most pages of pictures to keep, about 22 MB each
};

struct Timing
{
    double tick = 0, moving = 0, fixed = 0; // milliseconds a tick
    double game = 0;                        // the part of the tick spent on windows and the pointer
    double slowest = 0;
    int ticks = 0, late = 0, chunksSent = 0, layers = 0, pictures = 0, restarts = 0;
};

class LivePark
{
public:
    static constexpr int kChunk = 16; // tiles along each side

    void start(std::string home, std::string park, Region region, bool resume = false);
    void stop();

    int across() const { return (region.size + kChunk - 1) / kChunk; }
    int chunks() const { return across() * across() + 1; } // the last is the cut sides of the block of land
    Region where() const { return { cornerX, cornerY, sizeShown, region.layers }; }

    std::atomic<bool> running{ false };
    std::atomic<bool> ready{ false };
    std::atomic<float> ground{ 0 }; // lowest land, game units
    std::atomic<int> sentTo{ -1 }; // a tile that the game's windows asked to see, x + y * 1024
    std::atomic<float> eyeX{ 1e6f }, eyeY{ 1e6f }; // the viewer, game units, held still while the head only sways

    std::atomic<float> earX{ 0 }, earY{ 0 }, earDistance{ 3000 }; // the spot looked at, and how far off it is

    static int rotationSeen(float towardsX, float towardsY) { return towardsY >= 0 ? (towardsX >= 0 ? 0 : 1) : (towardsX >= 0 ? 3 : 2); }
    int rotationAt(int tileX, int tileY) const { return rotationSeen(eyeX - float(tileX * 32 + 16), eyeY - float(tileY * 32 + 16)); }
    // A bit for each rotation that something in this chunk shows. Its objects reach up to 6 tiles past its edge.
    int rotationsOf(int chunk) const
    {
        int x = cornerX + chunk % across() * kChunk, y = cornerY + chunk / across() * kChunk, bits = 0;
        for (int ty : { y - 6, y + kChunk + 5 })
            for (int tx : { x - 6, x + kChunk + 5 })
                bits |= 1 << rotationAt(tx, ty);
        return bits;
    }

    bool take(Update& out);
    void point(const Pointer& pointer);
    std::vector<Panel> panels();
    void showMenu(std::vector<MenuRow> rows); // none to close it
    std::atomic<bool> closeWindows{ false };
    std::atomic<float> hitDistance{ -1 }; // along the pointer's ray, or below 0 when it misses the park
    Timing timing(); // since the last call
    std::string problem();

private:
    struct Place
    {
        int layer = -1, x = 0, y = 0;
    };
    struct Shelf
    {
        int layer, y, height, used;
        std::vector<Picture> waiting; // side by side, to be sent as one
    };
    struct Book;

    void run();
    void live();
    void send(Update&& update);

    void centreOnEntrance();
    void centreOn(int tileX, int tileY);
    void save();
    void remember();
    bool goOn(); // with the park that was saved when the headset last came off

    Region region;
    std::atomic<int> cornerX{ 0 }, cornerY{ 0 }, sizeShown{ 0 };
    std::mutex pointing;
    std::deque<Pointer> pointers;
    std::vector<Panel> shown;
    std::vector<MenuRow> menu;
    std::string home, file, saved;
    bool resume = false;
    std::thread thread;
    std::mutex lock;
    std::condition_variable room;
    std::deque<Update> updates;
    Timing times;
    std::string trouble;
    std::atomic<bool> ending{ false };
};
