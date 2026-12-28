// The game's interface code asks SDL for keys, the clipboard and joysticks. The headset has none of them, so these answer
// for SDL. Only the functions that the interface code calls are here.
#include "sdl.h"

#include <SDL.h>
#include <chrono>
#include <cstring>
#include <string>

int gHeldKeys = 0;

namespace
{
    std::string clipboard;
    bool typing = false;
    uint8_t keys[SDL_NUM_SCANCODES]{};
}

extern "C"
{
SDL_Keymod SDL_GetModState()
{
    return SDL_Keymod(gHeldKeys);
}
const Uint8* SDL_GetKeyboardState(int* count)
{
    if (count != nullptr)
        *count = SDL_NUM_SCANCODES;
    return keys;
}
const char* SDL_GetKeyName(SDL_Keycode key)
{
    static char name[2]{};
    name[0] = key > 32 && key < 127 ? char(key >= 'a' && key <= 'z' ? key - 32 : key) : 0;
    return name;
}
SDL_Keycode SDL_GetKeyFromName(const char* name)
{
    if (name == nullptr || name[0] == 0 || name[1] != 0)
        return SDLK_UNKNOWN;
    char c = name[0];
    return SDL_Keycode(c >= 'A' && c <= 'Z' ? c + 32 : c);
}
SDL_Keycode SDL_GetKeyFromScancode(SDL_Scancode)
{
    return SDLK_UNKNOWN;
}
SDL_Scancode SDL_GetScancodeFromKey(SDL_Keycode)
{
    return SDL_SCANCODE_UNKNOWN;
}
Uint32 SDL_GetTicks()
{
    static auto start = std::chrono::steady_clock::now();
    return Uint32(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count());
}
Uint32 SDL_GetMouseState(int* x, int* y)
{
    if (x != nullptr)
        *x = 0;
    if (y != nullptr)
        *y = 0;
    return 0;
}
SDL_bool SDL_SetHint(const char*, const char*)
{
    return SDL_TRUE;
}
void SDL_EnableScreenSaver()
{
}
void SDL_DisableScreenSaver()
{
}
void SDL_StartTextInput()
{
    typing = true;
}
void SDL_StopTextInput()
{
    typing = false;
}
SDL_bool SDL_IsTextInputActive()
{
    return typing ? SDL_TRUE : SDL_FALSE;
}
void SDL_SetTextInputRect(const SDL_Rect*)
{
}
int SDL_SetClipboardText(const char* text)
{
    clipboard = text;
    return 0;
}
SDL_bool SDL_HasClipboardText()
{
    return clipboard.empty() ? SDL_FALSE : SDL_TRUE;
}
char* SDL_GetClipboardText()
{
    return strdup(clipboard.c_str());
}
void SDL_free(void* memory)
{
    free(memory);
}
int SDL_NumJoysticks()
{
    return 0;
}
SDL_bool SDL_IsGameController(int)
{
    return SDL_FALSE;
}
SDL_GameController* SDL_GameControllerOpen(int)
{
    return nullptr;
}
void SDL_GameControllerClose(SDL_GameController*)
{
}
Sint16 SDL_GameControllerGetAxis(SDL_GameController*, SDL_GameControllerAxis)
{
    return 0;
}
SDL_Joystick* SDL_GameControllerGetJoystick(SDL_GameController*)
{
    return nullptr;
}
Uint8 SDL_JoystickGetButton(SDL_Joystick*, int)
{
    return 0;
}
Uint8 SDL_JoystickGetHat(SDL_Joystick*, int)
{
    return 0;
}
int SDL_JoystickNumHats(SDL_Joystick*)
{
    return 0;
}
}
