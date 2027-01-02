#pragma once
// The game's own windows, drawn as separate pictures and used with a pointer instead of a mouse.

#include "scene.h"

#include <cstdint>
#include <functional>
#include <memory>
#include <openrct2/world/Location.hpp>
#include <string>
#include <tuple>
#include <vector>

namespace OpenRCT2
{
    struct IContext;
}

struct Panel
{
    enum Role : uint8_t
    {
        window,
        toolbar,  // the row of buttons along the top of the game's screen
        status,   // park rating, money, date and news
        attached, // a menu or a tip that belongs to another panel
        notice,   // an error or a tip about something in the park
        keyboard,
    };
    uint32_t id = 0;
    Role role = window;
    uint32_t parent = 0; // for attached panels
    int kind = 0;        // the game's window class
    int x = 0, y = 0;    // place on the game's screen
    int width = 0, height = 0;
    int titleHeight = 0;    // the bar to drag it by, 0 if none
    int closeFrom = 0, closeTo = 0; // the close button, left and right
    uint32_t version = 0;   // changes with the picture
    std::shared_ptr<const std::vector<uint32_t>> pixels; // red, green, blue, opacity
};

// A line of our own menu: a button, or a value with a button to each side.
struct MenuRow
{
    static constexpr int kWidth = 250, kTitle = 15, kHeight = 17, kLess = 146, kMore = 230; // in game pixels
    std::string label, value;
    bool operator==(const MenuRow&) const = default;
};

// What the laser points at, and which buttons are down.
struct Pointer
{
    enum Over : uint8_t
    {
        nothing,
        park,
        panel,
    } over = nothing;
    uint32_t panelId = 0;
    float x = 0, y = 0;                      // on the panel, in game pixels
    float origin[3]{}, direction[3]{};       // the ray in game units, for the park
    float eye[2]{};                          // where the head is, game units
    bool left = false, right = false;
    int wheel = 0;
    bool rotatePiece = false;
};

struct ParkHit
{
    bool found = false;
    float x = 0, y = 0, z = 0; // game units
    int tileX = 0, tileY = 0;
    int rotation = 0;
    int what = 0; // the game's ViewportInteractionItem
    float distance = 0; // along the ray, in lengths of its direction
};

// Where the park is heard from: the spot looked at, and how far away the head is.
struct Ear
{
    float x = 0, y = 0, distance = 3000; // game units
    int rotation = 0;
};

// Finds what the ray meets.
using Pick = std::function<ParkHit(const Pointer&, Reach)>;

class Interface
{
public:
    static constexpr int kWidth = 700, kHeight = 600;
    static constexpr uint32_t kKeyboard = 1, kMenu = 2;

    static std::unique_ptr<OpenRCT2::IContext> createContext();

    void open(); // the windows that a game starts with
    void use(const Pointer& pointer, const Pick& pick);
    void play(const Ear& ear); // the game's own tick
    void tick(); // the windows, after the game's own tick and before the pointer
    std::vector<Panel> draw(int tick, const std::vector<MenuRow>& menu);
    void closeWindows();
    const ParkHit& hit() const { return last; }
    bool sentTo(int& tileX, int& tileY); // the game asked to show another place, for example from its map
    bool toolActive() const;
    uint32_t view() const; // the game's ViewportFlags, as its View menu left them

private:
    uint32_t idOf(const void* window, int kind, int number);
    void settleOn(const ParkHit& hit);
    void aim(const Pointer& pointer, const Pick& pick);
    void drawKeyboard(std::vector<Panel>& out);
    void drawMenu(std::vector<Panel>& out, const std::vector<MenuRow>& rows);
    void type(const Pointer& pointer);

    struct Known
    {
        const void* window;
        int kind, number;
        uint32_t id;
        uint64_t hash = 0;
        Panel panel;
    };
    std::vector<Known> known;
    uint32_t nextId = 3, version = 0, lastPanel = 0;
    ParkHit last;
    Pointer before;
    bool held = false; // a button went down on the park and is still down
    float heldAt[3]{};
    bool capitals = false;
    bool far = false; // the park is heard from far away
    int cursorX = 0, cursorY = 0;
    uint32_t viewBefore = 0; // the view options, while a click is worked out
    std::tuple<uint8_t, CoordsXY, CoordsXY> clipBefore; // and the edges of the cut-away view
};
