// The Quest build reads no PNG files, so it needs no libpng.
#include <openrct2/core/Imaging.h>

#include <stdexcept>

namespace OpenRCT2::Imaging
{
    ImageFormat GetImageFormatFromPath(std::string_view)
    {
        return ImageFormat::png;
    }

    Image ReadFromFile(std::string_view, ImageFormat)
    {
        throw std::runtime_error("PNG images are not supported here.");
    }

    Image ReadFromBuffer(const std::vector<uint8_t>&, ImageFormat)
    {
        throw std::runtime_error("PNG images are not supported here.");
    }

    void WriteToFile(std::string_view, const ImageView&, ImageFormat)
    {
        throw std::runtime_error("PNG images are not supported here.");
    }

    void SetReader(ImageFormat, ImageReaderFunc)
    {
    }
} // namespace OpenRCT2::Imaging
