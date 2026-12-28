// Small pictures of single solid shapes, for the programs that compare them with the game's sprites.
#pragma once

#include "scene.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <openrct2/drawing/Palette.h>
#include <vector>

struct Picture
{
    int left = 0, top = 0, width = 0, height = 0;
    std::vector<uint8_t> pixels;
};

// One face of a solid shape and the sprite it shows, with its colours.
struct SolidFace
{
    ImageId image;
    Surface surface;
    const Corner* corners;
    size_t count;
};

inline Picture solidPicture(const std::vector<SolidFace>& faces, float turn, float tilt)
{
    float a = turn * float(M_PI) / 180, e = tilt * float(M_PI) / 180, zoom = std::sqrt(2.f);
    struct Spot { float x, y, depth, u, v; };
    auto place = [&](const Corner& c) {
        float x = c.x * std::cos(a) + c.y * std::sin(a), y = c.y * std::cos(a) - c.x * std::sin(a);
        float near = (x + y) / zoom, z = c.z * .81649658f;
        return Spot{ y - x, (near * std::sin(e) - z * std::cos(e)) * zoom, near * std::cos(e) + z * std::sin(e), c.u, c.v };
    };
    float x0 = 1e9f, y0 = 1e9f, x1 = -1e9f, y1 = -1e9f;
    for (auto& f : faces)
        for (size_t i = 0; i < f.count; i++)
        {
            Spot s = place(f.corners[i]);
            x0 = std::min(x0, s.x), y0 = std::min(y0, s.y), x1 = std::max(x1, s.x), y1 = std::max(y1, s.y);
        }
    if (faces.empty())
        return { 0, 0, 1, 1, { 0 } };
    Picture out{ int(std::floor(x0)), int(std::floor(y0)), int(std::ceil(x1) - std::floor(x0)) + 1, int(std::ceil(y1) - std::floor(y0)) + 1, {} };
    out.pixels.resize(size_t(out.width) * out.height);
    std::vector<float> depth(out.pixels.size(), -1e9f);
    for (auto& f : faces)
    {
        auto pixels = spritePixels(f.image.GetIndex());
        uint8_t colours[256];
        recolour(f.image, colours);
        for (size_t k = 2; k < f.count; k++)
        {
            Spot p = place(f.corners[0]), q = place(f.corners[k - 1]), r = place(f.corners[k]);
            float area = (q.x - p.x) * (r.y - p.y) - (q.y - p.y) * (r.x - p.x);
            if (area > -1e-4f)
                continue;
            for (int j = 0; j < out.height; j++)
                for (int i = 0; i < out.width; i++)
                {
                    float x = out.left + i + .5f, y = out.top + j + .5f;
                    float v = ((x - p.x) * (r.y - p.y) - (y - p.y) * (r.x - p.x)) / area;
                    float w = ((q.x - p.x) * (y - p.y) - (q.y - p.y) * (x - p.x)) / area;
                    if (v < 0 || w < 0 || v + w > 1)
                        continue;
                    float d = p.depth + v * (q.depth - p.depth) + w * (r.depth - p.depth);
                    int tu = int(p.u + v * (q.u - p.u) + w * (r.u - p.u)), tv = int(p.v + v * (q.v - p.v) + w * (r.v - p.v));
                    size_t at = size_t(j) * out.width + i;
                    if (d <= depth[at] || tu < 0 || tv < 0 || tu >= pixels.width || tv >= pixels.height)
                        continue;
                    uint8_t c = pixels.indices[size_t(tv) * pixels.width + tu];
                    if (c == 0 && f.surface == Surface::cutOut)
                        continue;
                    depth[at] = d, out.pixels[at] = c == 0 ? 10 : colours[c];
                }
        }
    }
    return out;
}

inline float missed(const Picture& of, const Picture& by)
{
    int total = 0, lost = 0;
    for (int j = 0; j < of.height; j++)
        for (int i = 0; i < of.width; i++)
        {
            if (of.pixels[size_t(j) * of.width + i] == 0)
                continue;
            bool found = false;
            for (int dy = -1; dy <= 1; dy++)
                for (int dx = -1; dx <= 1; dx++)
                {
                    int x = i + of.left - by.left + dx, y = j + of.top - by.top + dy;
                    found |= x >= 0 && y >= 0 && x < by.width && y < by.height && by.pixels[size_t(y) * by.width + x] != 0;
                }
            total++, lost += !found;
        }
    return total == 0 ? 100 : 100.f * lost / total;
}

inline void writeSheet(const char* path, const std::vector<std::vector<Picture>>& rows, int scale)
{
    int width = 0, height = 0;
    for (auto& row : rows)
    {
        int w = 0, h = 0;
        for (auto& p : row)
            w += p.width + 4, h = std::max(h, p.height + 4);
        width = std::max(width, w), height += h;
    }
    std::vector<uint8_t> sheet(size_t(width) * height);
    int y = 0;
    for (auto& row : rows)
    {
        int x = 0, h = 0;
        for (auto& p : row)
        {
            for (int i = 0; i < p.height; i++)
                std::copy_n(&p.pixels[size_t(i) * p.width], p.width, &sheet[size_t(y + i) * width + x]);
            x += p.width + 4, h = std::max(h, p.height + 4);
        }
        y += h;
    }
    auto* f = fopen(path, "wb");
    fprintf(f, "P6 %d %d 255\n", width * scale, height * scale);
    for (int j = 0; j < height * scale; j++)
        for (int i = 0; i < width * scale; i++)
        {
            uint8_t p = sheet[size_t(j / scale) * width + i / scale];
            auto& c = OpenRCT2::Drawing::gPalette[p];
            uint8_t rgb[3] = { c.red, c.green, c.blue };
            if (p == 0)
                rgb[0] = rgb[1] = rgb[2] = 90;
            fwrite(rgb, 1, 3, f);
        }
    fclose(f);
}
