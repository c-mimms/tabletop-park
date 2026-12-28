// Where files live and what the locale is, in place of OpenRCT2's macOS and Android versions.
#include "platform.h"

#include <openrct2/Context.h>
#include <openrct2/OpenRCT2.h>
#include <openrct2/config/Config.h>
#include <openrct2/core/Path.hpp>
#include <openrct2/core/RTL.h>
#include <openrct2/localisation/Currency.h>
#include <openrct2/localisation/Language.h>
#include <openrct2/platform/Platform.h>
#include <sys/stat.h>

std::string gHome;

std::string FixRTL(std::string& input)
{
    return input;
}

namespace OpenRCT2::Platform
{
    std::string GetFolderPath(SpecialFolder)
    {
        return gHome;
    }

    std::string GetDocsPath()
    {
        return {};
    }

    std::string GetInstallPath()
    {
        return Path::Combine(gHome, "data");
    }

    std::string GetCurrentExecutablePath()
    {
        return {};
    }

    u8string StrDecompToPrecomp(u8string_view input)
    {
        return u8string(input);
    }

    bool HandleSpecialCommandLineArgument(const char*)
    {
        return false;
    }

    uint16_t GetLocaleLanguage()
    {
        return LANGUAGE_ENGLISH_US;
    }

    CurrencyType GetLocaleCurrency()
    {
        return CurrencyType::dollars;
    }

    MeasurementFormat GetLocaleMeasurementFormat()
    {
        return MeasurementFormat::imperial;
    }

    SteamPaths GetSteamPaths()
    {
        return {};
    }

#ifdef __ANDROID__
    time_t FileGetModifiedTime(u8string_view path)
    {
        struct stat about;
        return stat(u8string(path).c_str(), &about) == 0 ? about.st_mtime : 100;
    }

    uint64_t GetLastModified(std::string_view path)
    {
        struct stat s{};
        return stat(std::string(path).c_str(), &s) == 0 ? s.st_mtime : 0;
    }

    uint64_t GetFileSize(std::string_view path)
    {
        struct stat s{};
        return stat(std::string(path).c_str(), &s) == 0 ? s.st_size : 0;
    }

    float GetDefaultScale()
    {
        return 1;
    }

    AssetCheckResult CheckAssetDirectoryExists(u8string_view)
    {
        return AssetCheckResult::notApplicable;
    }

    AssetCheckResult CheckAssetExists(u8string_view)
    {
        return AssetCheckResult::notApplicable;
    }

    AssetFileOpenResult OpenAssetFile(u8string_view)
    {
        return { AssetCheckResult::notApplicable, nullptr, 0 };
    }

    void CloseAssetFile(AssetHandle)
    {
    }

    uint64_t GetAssetPosition(AssetHandle)
    {
        return 0;
    }

    void SeekAsset(AssetHandle, int64_t, StreamSeekOrigin)
    {
    }

    uint64_t ReadAsset(AssetHandle, void*, uint64_t)
    {
        return 0;
    }

    uint64_t TryReadAsset(AssetHandle, void*, uint64_t)
    {
        return 0;
    }

    u8string GetAssetPath()
    {
        return {};
    }

    const std::vector<AssetInfo>& GetAssetList()
    {
        static const std::vector<AssetInfo> none;
        return none;
    }
#endif

    std::vector<std::string> GetSearchablePathsRCT1()
    {
        return {};
    }

    std::vector<std::string> GetSearchablePathsRCT2()
    {
        return { Path::Combine(gHome, "rct2") };
    }
} // namespace OpenRCT2::Platform

void useDiscs()
{
    OpenRCT2::gCustomRCT2DataPath = gHome + "/rct2";
    if (OpenRCT2::Path::DirectoryExists(gHome + "/rct1"))
        OpenRCT2::gCustomRCT1DataPath = gHome + "/rct1";
}

bool startEngine(OpenRCT2::IContext& context)
{
    OpenRCT2::Config::Get().general.rct1Path = OpenRCT2::gCustomRCT1DataPath;
    return context.Initialise();
}
