// Read-only zip files, in place of OpenRCT2's Zip.cpp and the libzip library.
#include <openrct2/core/Zip.h>

#include <openrct2/core/FileStream.h>
#include <openrct2/core/MemoryStream.h>

#include <algorithm>
#include <stdexcept>
#include <zlib.h>

using namespace OpenRCT2;

static std::string slashes(std::string_view path)
{
    std::string s(path);
    std::replace(s.begin(), s.end(), '\\', '/');
    return s;
}

std::optional<size_t> IZipArchive::GetIndexFromPath(std::string_view path) const
{
    auto wanted = slashes(path);
    if (!wanted.empty())
        for (size_t i = 0; i < GetNumFiles(); i++)
            if (slashes(GetFileName(i)) == wanted)
                return i;
    return std::nullopt;
}

bool IZipArchive::Exists(std::string_view path) const
{
    return GetIndexFromPath(path).has_value();
}

namespace
{
    struct Entry
    {
        std::string name;
        uint32_t method, packed, size, crc, header;
    };

    class Archive final : public IZipArchive
    {
        std::vector<uint8_t> bytes;
        std::vector<Entry> entries;

        uint32_t get(size_t at, int count) const
        {
            if (at + count > bytes.size())
                throw std::runtime_error("Zip file is cut short.");
            uint32_t v = 0;
            for (int i = 0; i < count; i++)
                v |= uint32_t(bytes[at + i]) << (8 * i);
            return v;
        }

    public:
        explicit Archive(std::string_view path)
        {
            FileStream file(path, FileMode::open);
            bytes.resize(file.GetLength());
            file.Read(bytes.data(), bytes.size());
            size_t end = bytes.size() < 22 ? 0 : bytes.size() - 22;
            while (end > 0 && get(end, 4) != 0x06054b50)
                end--;
            if (get(end, 4) != 0x06054b50)
                throw std::runtime_error("Not a zip file.");
            size_t at = get(end + 16, 4);
            for (uint32_t n = get(end + 10, 2); n > 0; n--)
            {
                if (get(at, 4) != 0x02014b50)
                    throw std::runtime_error("Zip file has a damaged file list.");
                auto length = get(at + 28, 2);
                get(at + 46 + length, 0);
                entries.push_back({ std::string(bytes.begin() + at + 46, bytes.begin() + at + 46 + length), get(at + 10, 2),
                                    get(at + 20, 4), get(at + 24, 4), get(at + 16, 4), get(at + 42, 4) });
                at += 46 + length + get(at + 30, 2) + get(at + 32, 2);
            }
        }

        size_t GetNumFiles() const override
        {
            return entries.size();
        }

        std::string GetFileName(size_t index) const override
        {
            return entries.at(index).name;
        }

        uint64_t GetFileSize(size_t index) const override
        {
            return entries.at(index).size;
        }

        std::vector<uint8_t> GetFileData(std::string_view path) const override
        {
            auto index = GetIndexFromPath(path);
            if (!index.has_value())
                return {};
            const auto& e = entries[*index];
            size_t at = size_t(e.header) + 30 + get(e.header + 26, 2) + get(e.header + 28, 2);
            if (at + e.packed > bytes.size())
                return {};
            std::vector<uint8_t> out(e.size);
            if (e.method == 0 && e.packed == e.size)
                std::copy_n(bytes.begin() + at, e.size, out.begin());
            else if (e.method == 8)
            {
                z_stream z{};
                z.next_in = const_cast<Bytef*>(bytes.data() + at);
                z.avail_in = e.packed;
                z.next_out = out.data();
                z.avail_out = e.size;
                inflateInit2(&z, -15);
                int result = inflate(&z, Z_FINISH);
                inflateEnd(&z);
                if (result != Z_STREAM_END || z.avail_out != 0)
                    return {};
            }
            else
                return {};
            if (crc32(0, out.data(), static_cast<uInt>(out.size())) != e.crc)
                return {};
            return out;
        }

        std::unique_ptr<IStream> GetFileStream(std::string_view path) const override
        {
            if (!Exists(path))
                return {};
            return std::make_unique<MemoryStream>(GetFileData(path));
        }

        void SetFileData(std::string_view, std::vector<uint8_t>&&) override
        {
            throw std::runtime_error("Zip files are read-only here.");
        }

        void DeleteFile(std::string_view) override
        {
            throw std::runtime_error("Zip files are read-only here.");
        }

        void RenameFile(std::string_view, std::string_view) override
        {
            throw std::runtime_error("Zip files are read-only here.");
        }
    };
} // namespace

namespace OpenRCT2::Zip
{
    std::unique_ptr<IZipArchive> Open(std::string_view path, ZipAccess access)
    {
        if (access != ZipAccess::read)
            throw std::runtime_error("Zip files are read-only here.");
        return std::make_unique<Archive>(path);
    }

    std::unique_ptr<IZipArchive> TryOpen(std::string_view path, ZipAccess access)
    {
        try
        {
            return Open(path, access);
        }
        catch (const std::exception&)
        {
            return nullptr;
        }
    }
} // namespace OpenRCT2::Zip
