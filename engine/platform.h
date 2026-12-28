#pragma once
#include <string>

// The one folder that holds the game's files: data (OpenRCT2's own), rct2 (from the disc) and what the engine writes.
extern std::string gHome;

namespace OpenRCT2
{
    struct IContext;
}

// Both discs' files are in HOME: `rct2`, and `rct1` when there is one. Call the first before making the context, the second to start it.
void useDiscs();
bool startEngine(OpenRCT2::IContext& context);
