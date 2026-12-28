// Plays the game with a made-up laser and writes each panel as a picture, to check the windows without a headset.
#include "pick.h"
#include "platform.h"
#include "scene.h"
#include "sound.h"

#include <cstdio>
#include <iostream>
#include <filesystem>
#include <fstream>
#include <openrct2/Context.h>
#include <openrct2/Game.h>
#include <openrct2/GameState.h>
#include <openrct2/OpenRCT2.h>
#include <openrct2/PlatformEnvironment.h>
#include <openrct2/drawing/NewDrawing.h>
#include <openrct2/drawing/Palette.h>
#include <openrct2/Input.h>
#include <openrct2/interface/Viewport.h>
#include <openrct2/interface/Window.h>
#include <openrct2/interface/WindowBase.h>
#include <openrct2/world/Map.h>
#include <openrct2/world/Park.h>
#include <openrct2/world/tile_element/TileElement.h>
#include <sstream>

using namespace OpenRCT2;

namespace OpenRCT2::Ui::Windows
{
    void ToggleSceneryWindow();
}

int main(int count, char** words)
{
    if (count < 4)
        return printf("play HOME PARK OUTPUT < steps\n"), 1;
    gHome = words[1];
    gOpenRCT2Headless = true;
    useDiscs();
    auto context = Interface::createContext();
    if (!startEngine(*context))
        return printf("no start\n"), 1;
    DrawingEngineInit();
    DrawingEngineResize();
    if (!context->LoadParkFromFile(words[2]))
        return printf("no park\n"), 1;
    gLegacyScene = LegacyScene::playing;
    gOpenRCT2Headless = false;
    Drawing::UpdatePaletteEffects();
    soundReady();
    Interface game;
    game.open();
    Ear ear{ 150 * 32, 178 * 32 };
    std::vector<int16_t> heard;
    Block block{ 1, 1, getGameState().mapSize.x - 1, getGameState().mapSize.y - 1 };
    int turn = 0, ticks = 0;
    Pick pick = [&](const Pointer& p, Reach reach) { return pickPark(p, block, [&](int, int) { return turn; }, reach); };
    std::vector<Panel> panels;
    Pointer p;
    auto run = [&](int n) {
        while (n-- > 0)
        {
            gCurrentRealTimeTicks++;
            game.play(ear);
            game.tick();
            heard.resize(heard.size() + kSoundRate / 40 * 2);
            soundMix(heard.data() + heard.size() - kSoundRate / 40 * 2, kSoundRate / 40);
            game.use(p, pick);
            p.wheel = 0, p.rotatePiece = false;
            panels = game.draw(ticks++, {});
        }
    };
    auto over = [&](int kind, float x, float y) {
        p.over = Pointer::nothing;
        for (auto& a : panels)
            if (a.kind == kind || (kind < 0 && a.role == Panel::keyboard))
                p.over = Pointer::panel, p.panelId = a.id, p.x = x < 0 ? a.width + x : x, p.y = y < 0 ? a.height + y : y;
        if (p.over == Pointer::nothing)
            printf("  no window %d\n", kind);
    };
    auto aim = [&](float x, float y, float z) {
        p.over = Pointer::park;
        p.origin[0] = x - 900, p.origin[1] = y - 700, p.origin[2] = z + 900;
        p.direction[0] = 900, p.direction[1] = 700, p.direction[2] = -900;
        if (turn == 2)
            p.origin[0] = x + 900, p.origin[1] = y + 700, p.direction[0] = -900, p.direction[1] = -700;
        p.eye[0] = p.origin[0], p.eye[1] = p.origin[1];
    };
    auto click = [&](bool right) {
        run(2);
        (right ? p.right : p.left) = true;
        for (int i = 0; i < 6; i++) // as unsteady as a hand
            p.origin[0] += i % 2 ? -3.f : 3.f, run(1);
        p.left = p.right = false;
        run(3);
    };
    run(10);
    std::string line;
    int picture = 0;
    while (std::getline(std::cin, line))
    {
        std::istringstream in(line);
        std::string word;
        in >> word;
        float a = 0, b = 0, c = 0;
        if (word == "click" || word == "over" || word == "press" || word == "wheel")
        {
            in >> c >> a >> b;
            over(int(c), a, b);
            if (word == "click")
                click(false);
            else if (word == "press")
                p.left = true, run(3);
            else if (word == "wheel")
            {
                int by = 0;
                in >> by;
                run(2), p.wheel = by, run(3);
            }
            else
                run(80);
        }
        else if (word == "park" || word == "right" || word == "aim" || word == "drag")
        {
            in >> a >> b >> c;
            aim(a * 32 + 16, b * 32 + 16, c);
            if (word == "park" || word == "right")
                click(word == "right");
            else
                p.left = word == "drag", run(3);
            for (auto& q : panels)
                if (q.role == Panel::notice)
                    printf("  notice, kind %d\n", q.kind);
            auto& h = game.hit();
            printf("  hit %d kind %d tile %d,%d at %.0f,%.0f,%.0f\n", h.found, h.what, h.tileX, h.tileY, h.x, h.y, h.z);
        }
        else if (word == "scan")
        {
            int seen[20][20]{}, same = 0, all = 0;
            for (int y = 150; y < 206; y += 2)
                for (int x = 123; x < 180; x += 2)
                {
                    aim(float(x) * 32 + 16, float(y) * 32 + 16, 120);
                    gInputFlags.unset(InputFlag::toolActive);
                    run(1);
                    auto h = game.hit();
                    if (!h.found)
                        continue;
                    auto* view = WindowGetMain()->viewport;
                    view->flags.set(ViewportFlag::clipView);
                    auto info = GetMapCoordinatesFromPosWindow(
                        WindowGetMain(), ContextGetCursorPosition(), kViewportInteractionItemAll);
                    view->flags.unset(ViewportFlag::clipView);
                    all++, same += int(info.interactionType) == h.what;
                    seen[h.what][int(info.interactionType)]++;
                }
            printf("  the game agrees on %d of %d\n", same, all);
            for (int a = 0; a < 20; a++)
                for (int b = 0; b < 20; b++)
                    if (seen[a][b] > 0)
                        printf("  laser %d game %d: %d\n", a, b, seen[a][b]);
        }
        else if (word == "paths" || word == "trees")
        {
            int found = 0;
            auto kind = word == "paths" ? TileElementType::path : TileElementType::smallScenery;
            for (int y = 1; y < getGameState().mapSize.y - 1; y++)
                for (int x = 1; x < getGameState().mapSize.x - 1; x++)
                    for (auto* e = MapGetFirstElementAt(TileCoordsXY{ x, y }); e != nullptr; e++)
                    {
                        if (e->getType() == kind && !e->isGhost() && MapIsLocationOwned({ x * 32, y * 32, e->getBaseZ() }))
                        {
                            if (++found % 40 == 1)
                                printf("  %s %d %d %d\n", word.c_str(), x, y, e->getBaseZ());
                        }
                        if (e->isLastForTile())
                            break;
                    }
            printf("  %d %s\n", found, word.c_str());
        }
        else if (word == "open")
            in >> a, ContextOpenWindow(WindowClass(int(a))), run(10);
        else if (word == "scenery")
            Ui::Windows::ToggleSceneryWindow(), run(10);
        else if (word == "up")
            p.left = p.right = false, run(3);
        else if (word == "turn")
            in >> turn;
        else if (word == "ear")
            in >> a >> b >> ear.distance >> ear.rotation, ear.x = a * 32 + 16, ear.y = b * 32 + 16;
        else if (word == "key")
            p.rotatePiece = true, run(2);
        else if (word == "run")
            in >> a, run(int(a));
        else if (word == "show")
        {
            printf("money %lld, tool %d\n", (long long)getGameState().park.cash, game.toolActive());
            for (auto& q : panels)
            {
                std::string name = std::string(words[3]) + "/" + std::to_string(picture) + "_" + std::to_string(q.kind) + "_"
                    + std::to_string(q.id) + ".ppm";
                std::ofstream f(name, std::ios::binary);
                f << "P6\n" << q.width << " " << q.height << "\n255\n";
                for (uint32_t v : *q.pixels)
                {
                    char rgb[3]{ char(v), char(v >> 8), char(v >> 16) };
                    if (v >> 24 == 0)
                        rgb[0] = char(255), rgb[1] = 0, rgb[2] = char(255);
                    f.write(rgb, 3);
                }
                printf("  %d: kind %d id %u role %d parent %u at %d,%d size %dx%d title %d\n", picture, q.kind, q.id, q.role,
                       q.parent, q.x, q.y, q.width, q.height, q.titleHeight);
            }
            picture++;
        }
    }
    soundSave(std::string(words[3]) + "/sound.wav", heard);
}
