#pragma once
// The few text operations OpenRCT2 asks of the ICU library, so that the Quest build needs no copy of it.
#include "utypes.h"

#include <cstring>
#include <string>
#include <string_view>

namespace icu
{
    class UnicodeString
    {
        std::u32string text;

        void append(std::string& out, char32_t c) const
        {
            if (c < 0x80)
                out += char(c);
            else if (c < 0x800)
                (out += char(0xC0 | c >> 6)) += char(0x80 | (c & 63));
            else if (c < 0x10000)
                ((out += char(0xE0 | c >> 12)) += char(0x80 | (c >> 6 & 63))) += char(0x80 | (c & 63));
            else
                (((out += char(0xF0 | c >> 18)) += char(0x80 | (c >> 12 & 63))) += char(0x80 | (c >> 6 & 63))) += char(
                    0x80 | (c & 63));
        }

    public:
        UnicodeString() = default;

        // Windows-1252 only: every other code page belongs to the East Asian names, which the tabletop never shows.
        UnicodeString(const char* src, const char*)
        {
            static constexpr char32_t high[] = U"\u20AC\uFFFD\u201A\u0192\u201E\u2026\u2020\u2021\u02C6\u2030\u0160\u2039\u0152"
                                               U"\uFFFD\u017D\uFFFD\uFFFD\u2018\u2019\u201C\u201D\u2022\u2013\u2014\u02DC\u2122"
                                               U"\u0161\u203A\u0153\uFFFD\u017E\u0178";
            for (; *src != 0; src++)
            {
                auto c = static_cast<unsigned char>(*src);
                text += c >= 0x80 && c < 0xA0 ? high[c - 0x80] : char32_t(c);
            }
        }

        static UnicodeString fromUTF32(const UChar32* src, size_t length)
        {
            UnicodeString s;
            s.text.assign(src, src + length);
            return s;
        }

        static UnicodeString fromUTF8(std::string_view src)
        {
            UnicodeString s;
            for (size_t i = 0; i < src.size();)
            {
                auto lead = static_cast<unsigned char>(src[i++]);
                int more = lead >= 0xF0 ? 3 : lead >= 0xE0 ? 2 : lead >= 0xC0 ? 1 : 0;
                char32_t c = more == 0 ? lead : lead & (0x3F >> more);
                for (; more > 0 && i < src.size(); more--)
                    c = c << 6 | (src[i++] & 63);
                s.text += c;
            }
            return s;
        }

        int32_t length() const
        {
            return static_cast<int32_t>(text.size());
        }

        void toUTF8String(std::string& out) const
        {
            for (auto c : text)
                append(out, c);
        }

        void toUTF32(UChar32* out, int32_t capacity, UErrorCode&) const
        {
            std::memcpy(out, text.data(), sizeof(UChar32) * static_cast<size_t>(capacity));
        }

        void toUpper()
        {
            for (auto& c : text)
                if ((c >= 'a' && c <= 'z') || (c >= 0xE0 && c <= 0xFE && c != 0xF7) || (c >= 0x3B1 && c <= 0x3C9 && c != 0x3C2)
                    || (c >= 0x430 && c <= 0x44F))
                    c -= 32;
        }
    };
} // namespace icu
