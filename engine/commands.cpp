// OpenRCT2's own command line, on the Mac only: openrct2 HOME COMMAND...
#include "platform.h"

#include <openrct2/Context.h>
#include <openrct2/OpenRCT2.h>
#include <openrct2/PlatformEnvironment.h>
#include <openrct2/command_line/ExitCode.h>

using namespace OpenRCT2;

int main(int argc, const char** argv)
{
    gHome = argv[1];
    useDiscs();
    argv[1] = argv[0];
    gOpenRCT2Headless = true;
    return CommandLineRun(argv + 1, argc - 1) == CommandLine::ExitCode::fail;
}
