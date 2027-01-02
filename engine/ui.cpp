#include "ui.h"

#include "sdl.h"
#include "sound.h"

#include <SDL.h>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <openrct2-ui/TextComposition.h>
#include <openrct2-ui/UiContext.h>
#include <openrct2-ui/WindowManager.h>
#include <openrct2-ui/input/InputManager.h>
#include <openrct2-ui/input/MouseInput.h>
#include <openrct2-ui/input/ShortcutIds.h>
#include <openrct2-ui/input/ShortcutManager.h>
#include <openrct2-ui/interface/InGameConsole.h>
#include <openrct2-ui/interface/Theme.h>
#include <openrct2-ui/interface/Widget.h>
#include <openrct2-ui/interface/Window.h>
#include <openrct2-ui/title/TitleSequencePlayer.h>
#include <openrct2-ui/windows/Windows.h>
#include <openrct2/Context.h>
#include <openrct2/Diagnostic.h>
#include <openrct2/Game.h>
#include <openrct2/Input.h>
#include <openrct2/PlatformEnvironment.h>
#include <openrct2/audio/AudioContext.h>
#include <openrct2/config/Config.h>
#include <openrct2/drawing/Drawing.h>
#include <openrct2/drawing/Drawing.String.h>
#include <openrct2/drawing/IDrawingEngine.h>
#include <openrct2/drawing/Palette.h>
#include <openrct2/drawing/Rectangle.h>
#include <openrct2/drawing/Text.h>
#include <openrct2/drawing/X8DrawingEngine.h>
#include <openrct2/interface/Viewport.h>
#include <openrct2/interface/Window.h>
#include <openrct2/interface/WindowBase.h>
#include <openrct2/paint/Paint.h>
#include <openrct2/scenes/title/TitleSequencePlayer.h>
#include <openrct2/ui/UiContext.h>
#include <openrct2/ui/WindowManager.h>
#include <openrct2/world/Location.hpp>
#include <openrct2/world/Map.h>

using namespace OpenRCT2;
using namespace OpenRCT2::Ui;
using OpenRCT2::Drawing::gPalette;
using OpenRCT2::Drawing::PaletteIndex;

namespace OpenRCT2
{
    void gameStateTick();
}

namespace
{
    int heardWidth = 0, heardHeight = 0; // the size of the game's screen while it works out what can be heard

    struct Engines final : Drawing::IDrawingEngineFactory
    {
        std::unique_ptr<Drawing::IDrawingEngine> Create(DrawingEngine, IUiContext& ui) override
        {
            return std::make_unique<Drawing::X8DrawingEngine>(ui);
        }
    };

    class Screen final : public IUiContext
    {
    public:
        CursorState cursor{};
        InputManager input;
        ShortcutManager shortcuts;
        InGameConsole console;
        TextComposition text;

        explicit Screen(IPlatformEnvironment& env)
            : shortcuts(env)
            , windows(CreateWindowManager())
        {
        }

        void InitialiseScriptExtensions() override
        {
        }
        void Tick() override
        {
            console.Update();
            windows->UpdateMapTooltip();
        }
        void Draw(Drawing::RenderTarget&) override
        {
        }
        void CreateWindow() override
        {
        }
        void CloseWindow() override
        {
        }
        void RecreateWindow() override
        {
        }
        void* GetWindow() override
        {
            return nullptr;
        }
        int32_t GetWidth() override
        {
            return heardWidth > 0 ? heardWidth : Interface::kWidth;
        }
        int32_t GetHeight() override
        {
            return heardHeight > 0 ? heardHeight : Interface::kHeight;
        }
        ScaleQuality GetScaleQuality() override
        {
            return ScaleQuality::nearestNeighbour;
        }
        void SetFullscreenMode(FullscreenMode) override
        {
        }
        const std::vector<Resolution>& GetFullscreenResolutions() override
        {
            return sizes;
        }
        bool HasFocus() override
        {
            return true;
        }
        void requestUserAttention() override
        {
        }
        bool IsMinimised() override
        {
            return false;
        }
        bool IsSteamOverlayActive() override
        {
            return false;
        }
        void ProcessMessages() override
        {
        }
        void TriggerResize() override
        {
        }
        void ShowMessageBox(const std::string& message) override
        {
            LOG_WARNING("%s", message.c_str());
        }
        int32_t ShowMessageBox(const std::string&, const std::string& message, const std::vector<std::string>&) override
        {
            LOG_WARNING("%s", message.c_str());
            return -1;
        }
        bool HasMenuSupport() override
        {
            return false;
        }
        int32_t ShowMenuDialog(const std::vector<std::string>&, const std::string&, const std::string&) override
        {
            return -1;
        }
        void OpenFolder(const std::string&) override
        {
        }
        void OpenURL(const std::string&) override
        {
        }
        std::string ShowFileDialog(const FileDialogDesc&) override
        {
            return {};
        }
        std::string ShowDirectoryDialog(const std::string&) override
        {
            return {};
        }
        bool HasFilePicker() const override
        {
            return false;
        }
        const CursorState* GetCursorState() override
        {
            return &cursor;
        }
        CursorID GetCursor() override
        {
            return shape;
        }
        void SetCursor(CursorID id) override
        {
            shape = id;
        }
        void SetCursorScale(uint8_t) override
        {
        }
        void SetCursorVisible(bool) override
        {
        }
        ScreenCoordsXY GetCursorPosition() override
        {
            return cursor.position;
        }
        void SetCursorPosition(const ScreenCoordsXY&) override
        {
        }
        void SetCursorTrap(bool) override
        {
        }
        const uint8_t* GetKeysState() override
        {
            return SDL_GetKeyboardState(nullptr);
        }
        const uint8_t* GetKeysPressed() override
        {
            return pressed;
        }
        void SetKeysPressed(uint32_t, uint8_t) override
        {
        }
        std::shared_ptr<Drawing::IDrawingEngineFactory> GetDrawingEngineFactory() override
        {
            return std::make_shared<Engines>();
        }
        void DrawWeatherAnimation(Drawing::IWeatherDrawer*, Drawing::RenderTarget&, Drawing::DrawWeatherFunc) override
        {
        }
        bool IsTextInputActive() override
        {
            return text.IsActive();
        }
        TextInputSession* StartTextInput(u8string& buffer, size_t maxLength) override
        {
            return text.Start(buffer, maxLength);
        }
        void StopTextInput() override
        {
            text.Stop();
        }
        IWindowManager* GetWindowManager() override
        {
            return windows.get();
        }
        bool SetClipboardText(const utf8* target) override
        {
            return SDL_SetClipboardText(target) == 0;
        }
        ITitleSequencePlayer* GetTitleSequencePlayer() override
        {
            if (title == nullptr)
                title = Title::CreateTitleSequencePlayer();
            return title.get();
        }

    private:
        std::unique_ptr<IWindowManager> windows;
        std::unique_ptr<ITitleSequencePlayer> title;
        std::vector<Resolution> sizes{ { Interface::kWidth, Interface::kHeight } };
        CursorID shape = CursorID::arrow;
        uint8_t pressed[SDL_NUM_SCANCODES]{};
    };

    Screen& screen()
    {
        return static_cast<Screen&>(GetContext()->GetUiContext());
    }

    constexpr int kAway = 20000;

    void shift(WindowBase& w, int by)
    {
        w.windowPos.x += by;
        if (w.viewport != nullptr)
            w.viewport->pos.x += by;
    }

    bool isStuckTo(WindowBase& w, bool& tip)
    {
        tip = w.classification == WindowClass::tooltip;
        return tip || w.classification == WindowClass::dropdown;
    }

    Panel::Role roleOf(WindowBase& w)
    {
        switch (w.classification)
        {
            case WindowClass::topToolbar:
                return Panel::toolbar;
            case WindowClass::parkInfoPanel:
            case WindowClass::dateInfoPanel:
            case WindowClass::gameStatusBar:
                return Panel::status;
            case WindowClass::tooltip:
            case WindowClass::dropdown:
                return Panel::attached;
            case WindowClass::error:
            case WindowClass::mapTooltip:
                return Panel::notice;
            default:
                return Panel::window;
        }
    }

    // Raising land follows how far the pointer goes up or down, not which tile it is over.
    bool dragsUpAndDown()
    {
        auto kind = gCurrentToolWidget.windowClassification;
        return kind == WindowClass::land || kind == WindowClass::water;
    }

    const char* const kRows[2][4]{
        { "1234567890", "qwertyuiop", "asdfghjkl'", "zxcvbnm,.-" },
        { "!?#$%&*()+", "QWERTYUIOP", "ASDFGHJKL\"", "ZXCVBNM:;_" },
    };
    constexpr int kKey = 30, kEdge = 6, kKeyboardWidth = 10 * kKey + 2 * kEdge, kKeyboardHeight = 5 * kKey + 2 * kEdge;
    const char* const kLastRow[5]{ "Shift", "Space", "Left", "Delete", "Enter" };
}

std::unique_ptr<IUiContext> OpenRCT2::Ui::CreateUiContext(IPlatformEnvironment& env)
{
    return std::make_unique<Screen>(env);
}
InGameConsole& OpenRCT2::Ui::GetInGameConsole()
{
    return screen().console;
}
InputManager& OpenRCT2::Ui::GetInputManager()
{
    return screen().input;
}
ShortcutManager& OpenRCT2::Ui::GetShortcutManager()
{
    return screen().shortcuts;
}

std::unique_ptr<IContext> Interface::createContext()
{
    auto env = CreatePlatformEnvironment();
    auto ui = CreateUiContext(*env);
    return CreateContext(std::move(env), createSound(), std::move(ui));
}

void Interface::open()
{
    known.clear();
    held = false;
    before = {};
    if (GetWindowManager()->FindByClass(WindowClass::topToolbar) == nullptr)
        GameCreateWindows();
}

bool Interface::toolActive() const
{
    return gInputFlags.has(InputFlag::toolActive);
}

uint32_t Interface::idOf(const void* window, int kind, int number)
{
    for (auto& k : known)
        if (k.window == window && k.kind == kind && k.number == number)
            return k.id;
    known.push_back({ window, kind, number, nextId++ });
    return known.back().id;
}

// Turn the game's hidden main view so that the middle of its screen shows the spot that the laser meets.
void Interface::aim(const Pointer& p, const Pick& pick)
{
    auto* main = WindowGetMain();
    if (main == nullptr || main->viewport == nullptr)
        return;
    auto* view = main->viewport;
    bool tool = toolActive();
    bool anything = !tool || p.right || gCurrentToolWidget.windowClassification == WindowClass::tileInspector
        || gCurrentToolId == Tool::entranceDown || gCurrentToolId == Tool::paintDown || gCurrentToolId == Tool::crosshair;
    // A guest on a path must not stop the path from being removed.
    bool removes = p.right
        && ((tool && gInputFlags.has(InputFlag::allowRightMouseRemoval))
            || GetWindowManager()->FindByClass(WindowClass::footpath) != nullptr);
    // The game drops a right click when its pointer moves at all, and a hand always does.
    bool still = before.over == Pointer::park && before.right && last.found;
    ParkHit now = still ? last : pick(p, removes ? Reach::things : anything ? Reach::everything : Reach::ground);
    bool wasDown = before.over == Pointer::park && (before.left || before.right);
    bool down = p.left || p.right;
    held = down && (wasDown || held);

    if (held && tool && dragsUpAndDown())
    {
        // The spot on an upright wall through the place where the drag began, square to the laser.
        float nx = p.direction[0], ny = p.direction[1], along = nx * nx + ny * ny;
        if (along > 1e-9f)
        {
            float t = ((heldAt[0] - p.origin[0]) * nx + (heldAt[1] - p.origin[1]) * ny) / along;
            now = last;
            now.x = heldAt[0], now.y = heldAt[1], now.z = p.origin[2] + t * p.direction[2];
            now.distance = t, now.found = true;
        }
    }
    if (!now.found)
    {
        last = now;
        cursorX = cursorY = -1;
        return;
    }
    last = now;
    if (!held && !still)
    {
        if (int turn = (now.rotation - view->rotation) & 3; turn != 0)
        {
            view->rotation = now.rotation;
            Windows::gWindowSceneryRotation = (Windows::gWindowSceneryRotation + turn) & 3;
            WindowVisitEach([](WindowBase* w) { w->onViewportRotate(); });
        }
        view->zoom = ZoomLevel{ 0 };
        auto flat = Translate3DTo2DWithZ(view->rotation, { int(std::lround(now.x)), int(std::lround(now.y)), int(std::lround(now.z)) });
        view->viewPos = { flat.x - view->width / 2, flat.y - view->height / 2 };
        main->savedViewPos = view->viewPos;
        heldAt[0] = now.x, heldAt[1] = now.y, heldAt[2] = now.z;
    }
    auto flat = Translate3DTo2DWithZ(view->rotation, { int(std::lround(now.x)), int(std::lround(now.y)), int(std::lround(now.z)) });
    if (!still)
        cursorX = flat.x - view->viewPos.x, cursorY = flat.y - view->viewPos.y;
    // Things in front of the tile in the game's view would otherwise take the click.
    viewBefore = view->flags.holder;
    clipBefore = { gClipHeight, gClipSelectionA, gClipSelectionB };
    if ((p.right || before.right) && now.what != int(ViewportInteractionItem::entity))
        view->flags.set(ViewportFlag::hideGuests, ViewportFlag::hideStaff, ViewportFlag::hideVehicles);
    view->flags.set(ViewportFlag::clipView);
    gClipHeight = 255;
    gClipSelectionA = gClipSelectionB = CoordsXY{ now.tileX * 32, now.tileY * 32 };
    if (p.right && !still && now.what != int(ViewportInteractionItem::entity))
        settleOn(now);
}

// A shape covers other pixels than its picture does, so move to the nearest pixel where the game finds the same thing.
void Interface::settleOn(const ParkHit& hit)
{
    constexpr int kStep = 3, kRings = 24;
    auto* main = WindowGetMain();
    for (int ring = 0; ring <= kRings; ring++)
        for (int y = -ring; y <= ring; y++)
            for (int x = -ring; x <= ring; x += std::abs(y) == ring || ring == 0 ? 1 : 2 * ring)
            {
                ScreenCoordsXY at{ cursorX + x * kStep, cursorY + y * kStep };
                auto found = GetMapCoordinatesFromPosWindow(main, at, kViewportInteractionItemAll);
                if (int(found.interactionType) == hit.what && found.Loc.x / 32 == hit.tileX && found.Loc.y / 32 == hit.tileY)
                {
                    cursorX = at.x, cursorY = at.y;
                    return;
                }
            }
}

void Interface::use(const Pointer& p, const Pick& pick)
{
    auto& ui = screen();
    auto& c = ui.cursor;
    if (p.over == Pointer::panel && p.panelId == kKeyboard)
    {
        type(p);
        before = p;
        return;
    }

    WindowBase* target = nullptr;
    if (p.over == Pointer::panel)
        for (auto& k : known)
            if (k.id == p.panelId)
                for (auto& w : gWindowList)
                    if (w.get() == k.window && !w->flags.has(WindowFlag::dead))
                        target = w.get();
    if (p.over == Pointer::park)
        aim(p, pick);
    else
        last = {}, held = false;
    if (target != nullptr)
    {
        cursorX = target->windowPos.x + int(std::floor(p.x)), cursorY = target->windowPos.y + int(std::floor(p.y));
        if (target->classification != WindowClass::dropdown && target->classification != WindowClass::tooltip)
            lastPanel = p.panelId;
    }
    // The game needs a window under a held list, even when the press closed the list's own window.
    bool nothing = target == nullptr && (p.over != Pointer::park || !last.found) && InputGetState() != InputState::scrollLeft;
    auto* main = WindowGetMain();

    std::vector<std::pair<WindowBase*, uint32_t>> moved;
    for (auto& w : gWindowList)
    {
        bool tip, stuck = isStuckTo(*w, tip);
        bool keep = w.get() == target || (w.get() == main && !nothing) || (stuck && !tip && target != nullptr);
        if (!keep)
            shift(*w, kAway), moved.push_back({ w.get(), 0 });
    }

    // Out of the way of the windows, the game centres its view on the place that it is asked to show.
    bool aside = p.over == Pointer::panel && main != nullptr && main->viewport != nullptr;
    if (aside)
        main->viewport->pos.x -= 2 * kAway;

    c.left &= ~CURSOR_CHANGED, c.middle &= ~CURSOR_CHANGED, c.right &= ~CURSOR_CHANGED;
    c.old = 0, c.touch = false;
    c.position = { cursorX, cursorY };
    gHeldKeys = 0;
    auto button = [&](bool is, bool was, uint8_t& state, uint32_t number, MouseState press, MouseState release, int down, int up) {
        if (is == was)
            return;
        StoreMouseInput(is ? press : release, c.position);
        state = is ? CURSOR_PRESSED : CURSOR_RELEASED;
        c.old = is ? down : up;
        ui.input.queueInputEvent(
            InputEvent{ InputDeviceKind::mouse, 0, number, is ? InputEventState::down : InputEventState::release });
    };
    button(p.left, before.left, c.left, SDL_BUTTON_LEFT, MouseState::leftPress, MouseState::leftRelease, 1, 3);
    button(p.right, before.right, c.right, SDL_BUTTON_RIGHT, MouseState::rightPress, MouseState::rightRelease, 2, 4);
    c.any = c.left | c.middle | c.right;
    c.wheel -= p.wheel;
    if (p.rotatePiece && !before.rotatePiece)
        if (auto* s = ui.shortcuts.getShortcut(ShortcutId::kInterfaceRotateConstruction))
            s->action();

    ui.input.process();
    ContextHandleInput();
    GetWindowManager()->UpdateMouseWheel();

    for (auto& [w, unused] : moved)
        for (auto& still : gWindowList)
            if (still.get() == w)
                shift(*w, -kAway);
    if (main != nullptr && WindowGetMain() == main && main->viewport != nullptr)
    {
        if (p.over == Pointer::park && last.found)
        {
            main->viewport->flags.holder = viewBefore;
            CoordsXY tile{ last.tileX * 32, last.tileY * 32 };
            if (gClipSelectionA == tile && gClipSelectionB == tile) // else the cut-away window's own tool has just set them
                std::tie(gClipHeight, gClipSelectionA, gClipSelectionB) = clipBefore;
            else
                gClipHeight = std::get<0>(clipBefore);
        }
        if (aside)
            main->viewport->pos.x += 2 * kAway;
    }
    before = p;
}

uint32_t Interface::view() const
{
    auto* main = WindowGetMain();
    return main == nullptr || main->viewport == nullptr ? 0 : main->viewport->flags.holder;
}

bool Interface::sentTo(int& tileX, int& tileY)
{
    auto* main = WindowGetMain();
    if (main == nullptr || main->viewport == nullptr || !main->flags.has(WindowFlag::scrollingToLocation))
        return false;
    main->flags.unset(WindowFlag::scrollingToLocation);
    auto* view = main->viewport;
    ScreenCoordsXY middle{ main->savedViewPos.x + view->ViewWidth() / 2, main->savedViewPos.y + view->ViewHeight() / 2 };
    CoordsXY spot;
    for (int i = 0, z = 0; i < 6; i++)
        spot = ViewportPosToMapPos(middle, z, view->rotation), z = TileElementHeight(spot);
    tileX = spot.x / 32, tileY = spot.y / 32;
    return true;
}

// The game pans and fades each sound by its place in the main view. For the length of a tick, that view shows what the
// head looks at, as wide as the head is far away.
void Interface::play(const Ear& ear)
{
    auto* main = WindowGetMain();
    if (main == nullptr || main->viewport == nullptr)
        return gameStateTick();
    auto* view = main->viewport;
    const Viewport before = *view;
    far = ear.distance > (far ? 1800.f : 2200.f);
    int zoom = far ? 1 : 0, width = std::clamp(int(ear.distance * 1.2f), 900, 6000);
    heardWidth = width >> zoom, heardHeight = heardWidth * kHeight / kWidth;
    view->width = heardWidth, view->height = heardHeight;
    view->pos = { 0, 0 }, view->zoom = ZoomLevel{ int8_t(zoom) }, view->rotation = uint8_t(ear.rotation);
    CoordsXY spot{ int(ear.x), int(ear.y) };
    auto flat = Translate3DTo2DWithZ(view->rotation, { spot, TileElementHeight(spot) });
    view->viewPos = { flat.x - view->ViewWidth() / 2, flat.y - view->ViewHeight() / 2 };
    soundGain(std::clamp(1500 / ear.distance, .5f, 1.f));
    gameStateTick();
    heardWidth = heardHeight = 0;
    if (WindowGetMain() == main && main->viewport == view)
    {
        view->width = before.width, view->height = before.height, view->pos = before.pos;
        view->zoom = before.zoom, view->rotation = before.rotation, view->viewPos = before.viewPos;
    }
}

// The game's own order: its step first, so that what the last click queued is built, then its windows, then the next click.
// Windows updated between a click and the step leave the white preview of a ride inside the ride.
void Interface::tick()
{
    screen().Tick();
    WindowDispatchUpdateAll();
}

void Interface::closeWindows()
{
    GetWindowManager()->CloseAll();
}

std::vector<Panel> Interface::draw(int tick, const std::vector<MenuRow>& menu)
{
    WindowUpdateAll();
    auto* engine = GetContext()->GetDrawingEngine();
    std::vector<Panel> out;
    std::vector<WindowBase*> windows;
    for (auto& w : gWindowList)
        if (!w->flags.has(WindowFlag::dead) && w->classification != WindowClass::mainWindow && w->width > 0 && w->height > 0)
            windows.push_back(w.get());

    engine->BeginDraw();
    static std::vector<PaletteIndex> bits;
    for (auto* w : windows)
    {
        uint32_t id = idOf(w, int(w->classification), int(w->number));
        auto& k = *std::find_if(known.begin(), known.end(), [&](auto& a) { return a.id == id; });
        bool busy = id == lastPanel || roleOf(*w) == Panel::attached;
        bool due = k.panel.pixels == nullptr || k.panel.width != w->width || k.panel.height != w->height
            || (int(id) + tick) % (busy ? 2 : 6) == 0;
        if (due)
        {
            if (w->viewport != nullptr)
                ViewportUpdatePosition(w);
            w->onPrepareDraw();
            for (int i = 0; i < 3; i++)
                Drawing::gCurrentWindowColours[i] = w->colours[i].colour;
            bits.assign(size_t(w->width) * w->height, PaletteIndex{});
            Drawing::RenderTarget rt = *engine->getRT();
            rt.bits = bits.data();
            rt.x = rt.cullingX = w->windowPos.x, rt.y = rt.cullingY = w->windowPos.y;
            rt.width = rt.cullingWidth = w->width, rt.height = rt.cullingHeight = w->height;
            rt.pitch = 0, rt.zoom_level = ZoomLevel{ 0 };
            w->onDraw(rt);

            auto pixels = std::make_shared<std::vector<uint32_t>>(bits.size());
            uint64_t hash = 1469598103934665603ull ^ uint64_t(w->width) << 32 ^ uint64_t(w->height);
            for (size_t i = 0; i < bits.size(); i++)
            {
                auto index = size_t(bits[i]);
                auto& colour = gPalette[index];
                uint32_t v = index == 0 ? 0 : 0xff000000u | uint32_t(colour.blue) << 16 | uint32_t(colour.green) << 8 | colour.red;
                (*pixels)[i] = v;
                hash = (hash ^ v) * 1099511628211ull;
            }
            if (hash != k.hash || k.panel.pixels == nullptr)
            {
                k.hash = hash;
                k.panel.pixels = std::move(pixels);
                k.panel.version = ++version;
            }
        }
        auto& p = k.panel;
        p.id = id, p.role = roleOf(*w), p.kind = int(w->classification);
        p.x = w->windowPos.x, p.y = w->windowPos.y, p.width = w->width, p.height = w->height;
        p.parent = p.role == Panel::attached ? lastPanel : 0;
        p.titleHeight = 0, p.closeFrom = p.closeTo = 0;
        for (auto& widget : w->widgets)
        {
            if (widget.type == WidgetType::caption)
                p.titleHeight = widget.bottom + 1;
            else if (widget.type == WidgetType::closeBox && widget.top < 14)
                p.closeFrom = widget.left, p.closeTo = widget.right + 1;
        }
        out.push_back(p);
    }
    if (screen().text.IsActive())
        drawKeyboard(out);
    if (!menu.empty())
        drawMenu(out, menu);
    engine->EndDraw();

    std::erase_if(known, [&](auto& k) {
        return k.id != kKeyboard && std::none_of(windows.begin(), windows.end(), [&](auto* w) { return w == k.window; });
    });
    return out;
}

void Interface::drawKeyboard(std::vector<Panel>& out)
{
    static std::vector<PaletteIndex> bits;
    static Panel panel;
    static int shown = -1;
    if (shown != int(capitals))
    {
        shown = capitals;
        bits.assign(size_t(kKeyboardWidth) * kKeyboardHeight, PaletteIndex{});
        Drawing::RenderTarget rt = *GetContext()->GetDrawingEngine()->getRT();
        rt.bits = bits.data();
        rt.x = rt.y = rt.cullingX = rt.cullingY = rt.pitch = 0;
        rt.width = rt.cullingWidth = kKeyboardWidth, rt.height = rt.cullingHeight = kKeyboardHeight;
        rt.zoom_level = ZoomLevel{ 0 };
        ColourWithFlags grey{ Drawing::Colour::grey };
        auto box = [&](int x, int y, int w, int h) {
            Drawing::Rectangle::fillInset(rt, { { x, y }, { x + w - 1, y + h - 1 } }, grey);
        };
        auto key = [&](int x, int y, int w, const char* label) {
            box(x + 1, y + 1, w - 2, kKey - 2);
            drawText(rt, { x + w / 2, y + 9 }, u8string_view(label), { ColourWithFlags{ Drawing::Colour::white, { ColourFlag::withOutline } }, TextAlignment::centre });
        };
        box(0, 0, kKeyboardWidth, kKeyboardHeight);
        for (int row = 0; row < 4; row++)
            for (int i = 0; i < 10; i++)
            {
                char label[2]{ kRows[capitals][row][i], 0 };
                key(kEdge + i * kKey, kEdge + row * kKey, kKey, label);
            }
        for (int i = 0; i < 5; i++)
            key(kEdge + i * 2 * kKey, kEdge + 4 * kKey, 2 * kKey, kLastRow[i]);
        auto pixels = std::make_shared<std::vector<uint32_t>>(bits.size());
        for (size_t i = 0; i < bits.size(); i++)
        {
            auto& colour = gPalette[size_t(bits[i])];
            (*pixels)[i] = 0xff000000u | uint32_t(colour.blue) << 16 | uint32_t(colour.green) << 8 | colour.red;
        }
        panel.id = kKeyboard, panel.role = Panel::keyboard;
        panel.width = kKeyboardWidth, panel.height = kKeyboardHeight;
        panel.version = ++version, panel.pixels = std::move(pixels);
    }
    out.push_back(panel);
}

void Interface::drawMenu(std::vector<Panel>& out, const std::vector<MenuRow>& rows)
{
    static std::vector<MenuRow> shown;
    static Panel panel;
    if (shown != rows)
    {
        shown = rows;
        const int width = MenuRow::kWidth, height = MenuRow::kTitle + MenuRow::kHeight * int(rows.size()) + 3;
        std::vector<PaletteIndex> bits(size_t(width) * size_t(height), PaletteIndex{});
        Drawing::RenderTarget rt = *GetContext()->GetDrawingEngine()->getRT();
        rt.bits = bits.data();
        rt.x = rt.y = rt.cullingX = rt.cullingY = rt.pitch = 0;
        rt.width = rt.cullingWidth = width, rt.height = rt.cullingHeight = height;
        rt.zoom_level = ZoomLevel{ 0 };
        ColourWithFlags grey{ Drawing::Colour::grey }, blue{ Drawing::Colour::darkBlue };
        auto box = [&](int x, int y, int w, int h, ColourWithFlags colour) {
            Drawing::Rectangle::fillInset(rt, { { x, y }, { x + w - 1, y + h - 1 } }, colour);
        };
        auto text = [&](int x, int y, const std::string& words, TextAlignment side) {
            drawText(rt, { x, y }, u8string_view(words), { ColourWithFlags{ Drawing::Colour::white, { ColourFlag::withOutline } }, side });
        };
        box(0, 0, width, height, grey);
        box(1, 1, width - 2, MenuRow::kTitle - 2, blue);
        text(width / 2, 2, "Table and windows", TextAlignment::centre);
        box(width - 13, 2, 11, 11, grey);
        text(width - 7, 2, "x", TextAlignment::centre);
        for (int i = 0; i < int(rows.size()); i++)
        {
            int y = MenuRow::kTitle + i * MenuRow::kHeight + 1, tall = MenuRow::kHeight - 2;
            auto& row = rows[size_t(i)];
            if (row.value.empty())
            {
                box(3, y, width - 6, tall, grey);
                text(width / 2, y + 2, row.label, TextAlignment::centre);
                continue;
            }
            text(6, y + 2, row.label, TextAlignment::left);
            box(MenuRow::kLess, y, 17, tall, grey);
            text(MenuRow::kLess + 8, y + 2, "-", TextAlignment::centre);
            text((MenuRow::kLess + 17 + MenuRow::kMore) / 2, y + 2, row.value, TextAlignment::centre);
            box(MenuRow::kMore, y, 17, tall, grey);
            text(MenuRow::kMore + 8, y + 2, "+", TextAlignment::centre);
        }
        auto pixels = std::make_shared<std::vector<uint32_t>>(bits.size());
        for (size_t i = 0; i < bits.size(); i++)
        {
            auto& colour = gPalette[size_t(bits[i])];
            (*pixels)[i] = 0xff000000u | uint32_t(colour.blue) << 16 | uint32_t(colour.green) << 8 | colour.red;
        }
        panel.id = kMenu, panel.role = Panel::window, panel.kind = 1000;
        panel.width = width, panel.height = height;
        panel.titleHeight = MenuRow::kTitle, panel.closeFrom = width - 14, panel.closeTo = width;
        panel.version = ++version, panel.pixels = std::move(pixels);
    }
    out.push_back(panel);
}

void Interface::type(const Pointer& p)
{
    if (!p.left || before.left)
        return;
    int column = int((p.x - kEdge) / kKey), row = int((p.y - kEdge) / kKey);
    if (column < 0 || column > 9 || row < 0 || row > 4)
        return;
    auto& ui = screen();
    SDL_Event event{};
    auto insert = [&](char letter) {
        event.type = SDL_TEXTINPUT;
        event.text.text[0] = letter;
        ui.text.HandleMessage(&event);
    };
    auto press = [&](SDL_Keycode code) {
        event.type = SDL_KEYDOWN;
        event.key.keysym.sym = code;
        ui.text.HandleMessage(&event);
        for (auto state : { InputEventState::down, InputEventState::release })
            ui.input.queueInputEvent(InputEvent{ InputDeviceKind::keyboard, 0, uint32_t(code), state });
        ui.input.process();
    };
    if (row < 4)
    {
        insert(kRows[capitals][row][column]);
        if (row > 0)
            capitals = false;
        return;
    }
    switch (column / 2)
    {
        case 0:
            capitals = !capitals;
            break;
        case 1:
            insert(' ');
            break;
        case 2:
            press(SDLK_LEFT);
            break;
        case 3:
            press(SDLK_BACKSPACE);
            break;
        case 4:
            press(SDLK_RETURN);
            break;
    }
}
