#include "pose.h"
#include "scene.h"
#include "scrolls.h"
#include "shapes.h"
#include "rigs.h"
#include "signs.h"
#include "track.h"

#include <algorithm>
#include <array>
#include <climits>
#include <cmath>
#include <set>
#include <openrct2/drawing/Drawing.Sprite.h>
#include <openrct2/drawing/Drawing.h>
#include <openrct2/drawing/G1Element.h>
#include <openrct2/drawing/RenderTarget.h>
#include <openrct2/drawing/ScrollingText.h>
#include <openrct2/entity/EntityBase.h>
#include <openrct2/entity/EntityList.h>
#include <openrct2/interface/Viewport.h>
#include <openrct2/Context.h>
#include <openrct2/object/LargeSceneryEntry.h>
#include <openrct2/object/Object.h>
#include <openrct2/object/ObjectManager.h>
#include <openrct2/object/SmallSceneryEntry.h>
#include <openrct2/object/StationObject.h>
#include <openrct2/object/TerrainEdgeObject.h>
#include <openrct2/paint/Paint.Entity.h>
#include <openrct2/paint/Paint.h>
#include <openrct2/paint/tile_element/Paint.TileElement.h>
#include <openrct2/ride/Ride.h>
#include <openrct2/ride/RideData.h>
#include <openrct2/ride/Track.h>
#include <openrct2/ride/TrackData.h>
#include <openrct2/ride/CarEntry.h>
#include <openrct2/ride/Vehicle.h>
#include <openrct2/ride/VehicleSubpositionData.h>
#include <openrct2/ride/ted/TrackElementDescriptor.h>
#include <openrct2/world/Map.h>
#include <openrct2/world/tile_element/BannerElement.h>
#include <openrct2/world/tile_element/LargeSceneryElement.h>
#include <openrct2/world/tile_element/PathElement.h>
#include <openrct2/world/tile_element/Slope.h>
#include <openrct2/world/tile_element/EntranceElement.h>
#include <openrct2/world/tile_element/SmallSceneryElement.h>
#include <openrct2/world/tile_element/SurfaceElement.h>
#include <openrct2/world/tile_element/TileElement.h>
#include <openrct2/world/tile_element/TrackElement.h>
#include <optional>
#include <set>
#include <unordered_map>

using namespace OpenRCT2;
using namespace OpenRCT2::Drawing;

namespace
{
    // Turned so that the camera of the current rotation looks along (-1, -1, -1).
    struct Turned
    {
        float x, y, z;
    };
    struct Point
    {
        float x, y;
    };
    // z = height + slopeX * x + slopeY * y
    struct Plane
    {
        float height, slopeX, slopeY;
    };

    // Past a slope of 1 a surface that falls away from the camera shows its underside.
    constexpr float kSteepestAway = .6f;
    // Track closer to edge-on than this would be stretched too far along its own surface.
    constexpr float kLeastFacing = .68f;
    // Half a flat tile covers 512 pixels. Ground that covers fewer than this has too few to be a texture.
    constexpr float kEdgeOn = 100;
    // The same for the narrower faces of blocks.
    constexpr float kLeastOfBlock = 12;
    // The foot of a cliff goes this far down, so that no gap shows above the lower tile.
    constexpr float kIntoGround = 1.5f;

    Turned turn(float x, float y, float z, int rotation)
    {
        switch (rotation)
        {
            case 0:
                return { x, y, z };
            case 1:
                return { y, -x, z };
            case 2:
                return { -x, -y, z };
            default:
                return { -y, x, z };
        }
    }

    Turned turnBack(Turned p, int rotation)
    {
        return turn(p.x, p.y, p.z, (4 - rotation) & 3);
    }

    Point project(Turned p)
    {
        return { p.y - p.x, (p.x + p.y) / 2 - p.z };
    }

    Turned onPlane(Point s, Plane p)
    {
        // x = m - s.x / 2 and y = m + s.x / 2, so z is linear in m.
        float side = p.height + (p.slopeY - p.slopeX) * s.x / 2;
        float m = (s.y + side) / (1 - p.slopeX - p.slopeY);
        return { m - s.x / 2, m + s.x / 2, m - s.y };
    }

    Turned onSameX(Point s, float x)
    {
        return { x, x + s.x, x + s.x / 2 - s.y };
    }

    Turned onSameY(Point s, float y)
    {
        return { y - s.x, y, y - s.x / 2 - s.y };
    }

    Turned facing(Point s, float sum)
    {
        return { (sum - s.x) / 2, (sum + s.x) / 2, sum / 2 - s.y };
    }

    std::vector<Point> cut(const std::vector<Point>& in, Point normal, Point through)
    {
        std::vector<Point> out;
        auto side = [&](Point p) { return (p.x - through.x) * normal.x + (p.y - through.y) * normal.y; };
        for (size_t i = 0; i < in.size(); i++)
        {
            Point a = in[i], b = in[(i + 1) % in.size()];
            float da = side(a), db = side(b);
            if (da >= 0)
                out.push_back(a);
            if ((da > 0 && db < 0) || (da < 0 && db > 0))
                out.push_back({ a.x + (b.x - a.x) * da / (da - db), a.y + (b.y - a.y) * da / (da - db) });
        }
        return out;
    }

    struct Placer
    {
        Scene& scene;
        int rotation;
        ImageId image;
        Point origin; // screen position of the sprite's top left
        float width, height;
        float lift; // towards the camera: settles which of two touching surfaces is in front
        CoordsXY tile;
        bool always = false;
        std::optional<Turned> anchor = {};
        const ScrollingSign* sign = nullptr;

        template<typename F>
        void add(const std::vector<Point>& outline, Surface surface, F place)
        {
            if (outline.size() < 3)
                return;
            if (sign != nullptr)
            {
                addLetters(outline, place);
                return;
            }
            Face face{ image, surface, static_cast<uint8_t>(outline.size()), static_cast<uint32_t>(scene.corners.size()) };
            face.always = always, face.turns = anchor.has_value();
            face.tileX = int16_t(tile.x / 32), face.tileY = int16_t(tile.y / 32);
            if (anchor)
            {
                Turned a = turnBack(*anchor, rotation);
                face.anchorX = a.x, face.anchorY = a.y;
            }
            scene.faces.push_back(face);
            float clockwise = 0;
            for (size_t i = 0; i < outline.size(); i++)
            {
                Point a = outline[i], b = outline[(i + 1) % outline.size()];
                clockwise += a.x * b.y - b.x * a.y;
            }
            for (auto s : outline)
            {
                Turned t = place(s);
                t.x += lift, t.y += lift, t.z += lift;
                Corner corner{ 0, 0, 0, s.x - origin.x, s.y - origin.y };
                if (anchor)
                {
                    float x = t.x - anchor->x, y = t.y - anchor->y;
                    corner.side = (y - x) * float(M_SQRT1_2), corner.ahead = (x + y) * float(M_SQRT1_2);
                }
                t = turnBack(t, rotation);
                corner.x = t.x, corner.y = t.y, corner.z = t.z;
                scene.corners.push_back(corner);
            }
            if (clockwise > 0)
                std::reverse(scene.corners.end() - ptrdiff_t(outline.size()), scene.corners.end());
        }

        // Lays the letters of a scrolling sign flat on a face instead of the game's slanted picture of them.
        template<typename F>
        void addLetters(const std::vector<Point>& outline, F place)
        {
            Placer letter = *this;
            letter.sign = nullptr;
            letter.width = letter.height = kLetterSize;
            for (auto& run : kScrollRuns[sign->mode])
                for (auto& [column, picture] : sign->letters)
                {
                    int first = std::max(column, run.column), last = std::min(column + kLetterSize, run.column + run.length);
                    if (first >= last)
                        continue;
                    letter.image = picture;
                    auto onScreen = [&](float across, float down) {
                        return Point{ origin.x + run.x + across - run.column, origin.y + run.row + run.slope * (across - run.column) + down };
                    };
                    letter.origin = onScreen(float(column), 0);
                    float left = float(first), right = float(last);
                    std::vector<Point> shown{ onScreen(left, 0), onScreen(right, 0), onScreen(right, kLetterSize), onScreen(left, kLetterSize) };
                    float area = 0;
                    for (size_t i = 0; i < outline.size(); i++)
                    {
                        Point a = outline[i], b = outline[(i + 1) % outline.size()];
                        area += a.x * b.y - b.x * a.y;
                    }
                    for (size_t i = 0; i < outline.size() && shown.size() > 2; i++)
                    {
                        Point a = outline[i], b = outline[(i + 1) % outline.size()];
                        float side = area > 0 ? 1.f : -1.f;
                        shown = cut(shown, { (a.y - b.y) * side, (b.x - a.x) * side }, a);
                    }
                    size_t start = scene.corners.size();
                    letter.add(shown, Surface::cutOut, place);
                    for (size_t i = start; i < scene.corners.size(); i++)
                        scene.corners[i].v -= run.slope * scene.corners[i].u;
                }
        }

        std::vector<Point> whole() const
        {
            float right = origin.x + width, bottom = origin.y + height;
            return { origin, { right, origin.y }, { right, bottom }, { origin.x, bottom } };
        }

        // The three visible faces of a box, each carried on past the box so that no pixel is lost.
        void onBox(Turned front, Surface surface)
        {
            Point f = project(front);
            auto left = cut(whole(), { -1, 0 }, f);
            auto right = cut(whole(), { 1, 0 }, f);
            add(cut(left, { -.5f, 1 }, f), surface, [&](Point s) { return onSameX(s, front.x); });
            add(cut(right, { .5f, 1 }, f), surface, [&](Point s) { return onSameY(s, front.y); });
            Plane top{ front.z, 0, 0 };
            add(cut(left, { .5f, -1 }, f), surface, [&](Point s) { return onPlane(s, top); });
            add(cut(right, { -.5f, -1 }, f), surface, [&](Point s) { return onPlane(s, top); });
        }

    };

    struct Tile
    {
        Turned corner[4]; // in the order (0,0), (32,0), (32,32), (0,32)
        bool foldAcross;  // fold joins corners 1 and 3 instead of 0 and 2
    };

    Tile slopedTile(CoordsXY pos, int32_t height, uint8_t slope, int rotation)
    {
        auto z = GetSlopeCornerHeights(height, slope);
        float x = pos.x, y = pos.y;
        Tile tile{ { turn(x, y, z.south, rotation), turn(x + 32, y, z.east, rotation), turn(x + 32, y + 32, z.north, rotation),
                     turn(x, y + 32, z.west, rotation) },
                   false };
        tile.foldAcross = z.south + z.north != z.west + z.east && z.west == z.east;
        return tile;
    }

    // The game marks a tile under water on the water too. There the marker is flat, but where the highest corner of the
    // steepest land comes out of the water.
    uint8_t slopeShownAt(const SurfaceElement& land, int32_t height)
    {
        uint8_t slope = land.getSlope();
        if (height == land.getBaseZ())
            return slope;
        if (height != land.getBaseZ() + kLandHeightStep || !(slope & kTileSlopeDiagonalFlag))
            return kTileSlopeFlat;
        switch (slope & kTileSlopeRaisedCornersMask)
        {
            case kTileSlopeNCornerDown: return kTileSlopeSCornerUp;
            case kTileSlopeECornerDown: return kTileSlopeWCornerUp;
            case kTileSlopeSCornerDown: return kTileSlopeNCornerUp;
            case kTileSlopeWCornerDown: return kTileSlopeECornerUp;
        }
        return kTileSlopeFlat;
    }

    // Pixels that a triangle covers from a rotation, less than 0 when seen from below.
    float coverage(const Turned corners[3], int from, int rotation)
    {
        Point p[3];
        for (int i = 0; i < 3; i++)
        {
            Turned c = turnBack(corners[i], from);
            p[i] = project(turn(c.x, c.y, c.z, rotation));
        }
        return ((p[2].x - p[0].x) * (p[1].y - p[0].y) - (p[1].x - p[0].x) * (p[2].y - p[0].y)) / 2;
    }

    // The one rotation that a surface is taken from: the first that sees at least LEAST pixels of it, or else the best.
    template<typename F>
    int ownerOf(float least, F pixelsFrom)
    {
        int best = 0;
        float most = -1e9f;
        for (int rotation : { 0, 2, 1, 3 })
        {
            float seen = pixelsFrom(rotation);
            if (seen >= least)
                return rotation;
            if (seen > most)
                most = seen, best = rotation;
        }
        return best;
    }

    void addGround(Placer& placer, const Tile& tile, Surface surface)
    {
        static constexpr int kFolds[2][2][3] = { { { 0, 1, 2 }, { 0, 2, 3 } }, { { 1, 2, 3 }, { 1, 3, 0 } } };
        placer.always = true;
        for (auto& triangle : kFolds[tile.foldAcross])
        {
            Turned corners[3] = { tile.corner[triangle[0]], tile.corner[triangle[1]], tile.corner[triangle[2]] };
            if (ownerOf(kEdgeOn, [&](int from) { return coverage(corners, placer.rotation, from); }) != placer.rotation)
                continue;
            std::vector<Point> outline;
            for (auto& c : corners)
                outline.push_back(project(c));
            size_t next = 0;
            placer.add(outline, surface, [&](Point) { return corners[next++]; });
        }
    }

    // A tile's surface under a piece of straight track that climbs or falls.
    Plane trackPlane(const PaintStruct& ps, const TrackElement& track, int rotation)
    {
        auto& piece = TrackMetadata::GetTrackElementDescriptor(track.getTrackType());
        auto& path = piece.coordinates;
        float tiles = 1 + std::abs(path.x) / 32.f;
        float climb = (path.zEnd - path.zBegin) / tiles;
        float base = ps.Bounds.z;
        if (track.getTrackType() == TrackElemType::towerBase || path.rotationBegin != path.rotationEnd || path.y != 0 || climb == 0)
            return { base, 0, 0 };
        CoordsXY ahead = CoordsDirectionDelta[track.getDirection()];
        Turned way = turn(ahead.x / 32.f, ahead.y / 32.f, 0, rotation);
        Turned middle = turn(ps.MapPos.x + 16, ps.MapPos.y + 16, 0, rotation);
        float slopeX = way.x * climb / 32, slopeY = way.y * climb / 32;
        return { base + std::abs(climb) / 2 - slopeX * middle.x - slopeY * middle.y, slopeX, slopeY };
    }

    float leftBank(VehicleRoll roll) // in degrees
    {
        switch (roll)
        {
            case VehicleRoll::left22:
            case VehicleRoll::uninvertingLeft22:
                return 22.5f;
            case VehicleRoll::left45:
            case VehicleRoll::uninvertingLeft45:
                return 45;
            case VehicleRoll::right22:
            case VehicleRoll::uninvertingRight22:
                return -22.5f;
            case VehicleRoll::right45:
            case VehicleRoll::uninvertingRight45:
                return -45;
            case VehicleRoll::unbanked:
            case VehicleRoll::uninvertingUnbanked:
                return 0;
            default:
                return 90;
        }
    }

    // The plane through the path that trains take over one tile of a track piece, measured from the tile's corner
    // and unturned. Nothing for a level piece or one too steep to be a surface.
    std::optional<Plane> pathPlane(TrackElemType type, int direction, int sequence)
    {
        static std::unordered_map<int, std::optional<Plane>> known;
        auto [found, isNew] = known.try_emplace(int(type) << 8 | direction << 6 | sequence);
        auto& plane = found->second;
        if (!isNew)
            return plane;
        int size = VehicleGetMoveInfoSize(VehicleTrackSubposition::standard, type, uint8_t(direction));
        if (size < 4)
            return plane;
        auto* path = gTrackVehicleInfo[0][int(type) << 2 | direction]->info;
        auto& clearance = TrackMetadata::GetTrackElementDescriptor(type).sequenceData.sequences[size_t(sequence)].clearance;
        auto corner = CoordsXY{ clearance.x, clearance.y }.rotate(direction);
        std::vector<int> near(static_cast<size_t>(size));
        for (int i = 0; i < size; i++)
            near[size_t(i)] = i;
        auto away = [&](int i) {
            float x = std::abs(path[i].x - corner.x - 16.f), y = std::abs(path[i].y - corner.y - 16.f);
            return std::max(x, y);
        };
        std::sort(near.begin(), near.end(), [&](int a, int b) { return away(a) < away(b); });
        size_t inside = 0;
        while (inside < near.size() && away(near[inside]) <= 16)
            inside++;
        near.resize(std::min(near.size(), std::max<size_t>(inside, 6)));

        // Least squares over points on both sides of the path.
        double sum[3][4] = {};
        bool level = true;
        for (int i : near)
        {
            auto &before = path[std::max(i - 2, 0)], &after = path[std::min(i + 2, size - 1)];
            float dx = float(after.x - before.x), dy = float(after.y - before.y), dz = float(after.z - before.z);
            float along = std::hypot(dx, dy), bank = leftBank(path[i].roll);
            if (std::abs(bank) > 50 || along < 1 || std::abs(dz) > 1.8f * along)
                return plane;
            level = level && bank == 0 && std::abs(dz) < .1f * along;
            float drop = std::tan(bank * 3.14159265f / 180) * 8;
            for (int side : { -1, 1 })
            {
                double x = path[i].x - corner.x - side * 8 * dy / along, y = path[i].y - corner.y + side * 8 * dx / along;
                double row[4] = { 1, x, y, double(path[i].z) - clearance.z - side * drop };
                for (int a = 0; a < 3; a++)
                    for (int b = 0; b < 4; b++)
                        sum[a][b] += row[a] * row[b];
            }
        }
        if (level)
            return plane;
        for (int a = 0; a < 3; a++)
        {
            if (std::abs(sum[a][a]) < 1e-6)
                return plane;
            for (int b = 0; b < 3; b++)
                if (b != a)
                    for (int c = 3; c >= a; c--)
                        sum[b][c] -= sum[a][c] * sum[b][a] / sum[a][a];
        }
        plane = Plane{ float(sum[0][3] / sum[0][0]), float(sum[1][3] / sum[1][1]), float(sum[2][3] / sum[2][2]) };
        return plane;
    }

    std::optional<Plane> trackSurface(const PaintStruct& ps, const TrackElement& track, int rotation)
    {
        auto found = pathPlane(track.getTrackType(), track.getDirection(), track.getSequenceIndex());
        auto* ride = GetRide(track.getRideIndex());
        if (!found || ride == nullptr)
            return {};
        auto& plane = *found;
        Turned slope = turn(plane.slopeX, plane.slopeY, 0, rotation);
        int hang = ride->getRideTypeDescriptor().Heights.VehicleZOffset;
        plane.height += track.getBaseZ() + (hang > 20 ? hang : 0) - plane.slopeX * ps.MapPos.x - plane.slopeY * ps.MapPos.y;
        return Plane{ plane.height, slope.x, slope.y };
    }

    // Scenery that fills a tile, as faces around the middle of its floor, unturned. The outside of a face is the one
    // that shows a positive area.
    struct Block
    {
        std::vector<std::vector<Turned>> faces;
        bool hasGaps;
        bool mirrored; // the same from behind as from the front
    };

    float areaOnScreen(const std::vector<Turned>& corners)
    {
        float area = 0;
        for (size_t i = 0; i < corners.size(); i++)
        {
            Point a = project(corners[i]), b = project(corners[(i + 1) % corners.size()]);
            area += (b.x * a.y - a.x * b.y) / 2;
        }
        return area;
    }

    float areaOnFloor(const std::vector<Turned>& corners)
    {
        float area = 0;
        for (size_t i = 0; i < corners.size(); i++)
        {
            auto &a = corners[i], &b = corners[(i + 1) % corners.size()];
            area += (a.x * b.y - b.x * a.y) / 2;
        }
        return area;
    }

    using Heights = std::array<float, 4>; // of the corners, in the order of Tile

    Turned cornerOfTile(int i, float z)
    {
        return { i == 1 || i == 2 ? 16.f : -16.f, i >= 2 ? 16.f : -16.f, z };
    }

    Block cornerBlock(const Heights& top, const Heights& bottom, bool foldAcross)
    {
        static constexpr int kFolds[2][2][3] = { { { 0, 1, 2 }, { 0, 2, 3 } }, { { 1, 2, 3 }, { 1, 3, 0 } } };
        Block block{};
        for (auto& t : kFolds[foldAcross])
            block.faces.push_back({ cornerOfTile(t[0], top[size_t(t[0])]), cornerOfTile(t[1], top[size_t(t[1])]),
                                    cornerOfTile(t[2], top[size_t(t[2])]) });
        for (int i = 0; i < 4; i++)
        {
            int j = (i + 1) % 4;
            auto a = size_t(i), b = size_t(j);
            if (top[a] > bottom[a] || top[b] > bottom[b])
                block.faces.push_back(
                    { cornerOfTile(i, top[a]), cornerOfTile(i, bottom[a]), cornerOfTile(j, bottom[b]), cornerOfTile(j, top[b]) });
        }
        return block;
    }

    // A roof with its ridge down the middle of the tile, straight or arched.
    Block ridgeBlock(float eaves, float bottom, float rise, bool alongX, bool arched)
    {
        std::vector<Point> profile;
        int strips = arched ? 8 : 2;
        for (int i = 0; i <= strips; i++)
        {
            float angle = 3.14159265f * i / strips;
            profile.push_back({ -16 * std::cos(angle), eaves + rise * std::sin(angle) });
        }
        auto at = [&](float along, float across, float z) { return alongX ? Turned{ along, across, z } : Turned{ -across, along, z }; };
        Block block{};
        for (size_t i = 0; i + 1 < profile.size(); i++)
        {
            Point a = profile[i], b = profile[i + 1];
            block.faces.push_back({ at(-16, a.x, a.y), at(16, a.x, a.y), at(16, b.x, b.y), at(-16, b.x, b.y) });
        }
        for (float end : { -1.f, 1.f })
        {
            std::vector<Turned> face;
            if (eaves > bottom)
                face = { at(end * 16, -end * 16, bottom), at(end * 16, end * 16, bottom) };
            for (size_t i = 0; i < profile.size(); i++)
            {
                Point c = end > 0 ? profile[profile.size() - 1 - i] : profile[i];
                face.push_back(at(end * 16, c.x, c.y));
            }
            block.faces.push_back(face);
            if (eaves > bottom)
                block.faces.push_back({ at(end * 16, end * 16, eaves), at(end * 16, end * 16, bottom),
                                        at(-end * 16, end * 16, bottom), at(-end * 16, end * 16, eaves) });
        }
        block.mirrored = true;
        return block;
    }

    constexpr int kColumns = 64;
    struct Outline
    {
        std::array<float, kColumns> top, bottom; // top above bottom means that the column is empty
    };

    Outline outlineOf(const Block& block, int view)
    {
        Outline out;
        out.top.fill(1000), out.bottom.fill(-1000);
        for (auto& face : block.faces)
            for (size_t i = 0; i < face.size(); i++)
            {
                auto &c = face[i], &d = face[(i + 1) % face.size()];
                Point a = project(turn(c.x, c.y, c.z, view)), b = project(turn(d.x, d.y, d.z, view));
                if (a.x > b.x)
                    std::swap(a, b);
                if (b.x - a.x < .01f)
                    continue;
                for (int column = std::max(0, int(std::ceil(a.x + 31.5f))); column < kColumns && column - 31.5f <= b.x; column++)
                {
                    float y = a.y + (b.y - a.y) * (column - 31.5f - a.x) / (b.x - a.x);
                    out.top[size_t(column)] = std::min(out.top[size_t(column)], y);
                    out.bottom[size_t(column)] = std::max(out.bottom[size_t(column)], y);
                }
            }
        return out;
    }

    // Finds the block whose outlines match those of the four views. Nothing when no block comes close.
    std::optional<Block> measureBlock(uint32_t firstImage, int offset)
    {
        constexpr float kFurthestOff = 1.6f; // pixels, as a mean over all outlines
        Outline outlines[4];
        int inside = 0, filled = 0;
        for (int view = 0; view < 4; view++)
        {
            auto* g1 = GfxGetG1Element(ImageId(firstImage + uint32_t(view)));
            if (g1 == nullptr || g1->width < kColumns - 4 || g1->height <= 0)
                return {};
            auto sprite = spritePixels(firstImage + uint32_t(view));
            for (int column = 0; column < kColumns; column++)
            {
                int x = std::clamp(column - 32 - g1->xOffset, 0, sprite.width - 1), first = -1, last = -1;
                for (int y = 0; y < sprite.height; y++)
                    if (sprite.indices[size_t(y) * sprite.width + x] != 0)
                    {
                        first = first < 0 ? y : first;
                        last = y;
                        filled++;
                    }
                if (first < 0)
                    return {};
                inside += last - first + 1;
                outlines[view].top[size_t(column)] = float(first + g1->yOffset + offset - 16);
                outlines[view].bottom[size_t(column)] = float(last + 1 + g1->yOffset + offset - 16);
            }
        }

        auto snap = [](float z) {
            float step = std::round(z / 8) * 8;
            return std::abs(z - step) <= 2 ? step : z;
        };
        Heights top{}, bottom{};
        for (int view = 0; view < 4; view++)
            for (int i = 0; i < 4; i++)
            {
                Turned corner = cornerOfTile(i, 0);
                float x = project(turn(corner.x, corner.y, 0, view)).x;
                if (x == 0)
                    continue;
                size_t column = x < 0 ? 1 : kColumns - 2;
                top[size_t(i)] -= outlines[view].top[column] / 2;
                bottom[size_t(i)] -= outlines[view].bottom[column] / 2;
            }
        for (size_t i = 0; i < 4; i++)
            top[i] = snap(top[i]), bottom[i] = std::min(top[i], snap(bottom[i]));

        auto missBy = [&](const Block& block) {
            float sum = 0;
            for (int view = 0; view < 4; view++)
            {
                auto seen = outlineOf(block, view);
                for (size_t column = 0; column < kColumns; column++)
                    sum += std::abs(seen.top[column] - outlines[view].top[column])
                        + std::abs(seen.bottom[column] - outlines[view].bottom[column]);
            }
            return sum / (4 * 2 * kColumns);
        };

        // The hip or valley of a roof runs from its odd corner to the opposite one.
        bool oddOnFirst = std::abs(top[0] - top[2]) > std::abs(top[1] - top[3]);
        Block best = cornerBlock(top, bottom, !oddOnFirst);
        float least = missBy(best);
        auto consider = [&](Block block) {
            float miss = missBy(block);
            if (miss < least - .1f)
                least = miss, best = std::move(block);
        };
        consider(cornerBlock(top, bottom, oddOnFirst));
        auto [lowest, highest] = std::minmax_element(top.begin(), top.end());
        if (least > .8f && *highest - *lowest <= 4 && *highest < 48)
            for (int rise = 4; rise <= 24; rise++)
                for (bool alongX : { false, true })
                    for (bool arched : { false, true })
                        consider(ridgeBlock(*lowest, std::min(*lowest, bottom[0]), float(rise), alongX, arched));
        if (least > kFurthestOff)
            return {};
        best.hasGaps = filled < inside * .99f;
        return best;
    }

    std::unordered_map<uint32_t, std::optional<Block>> blocks;

    const Block* blockOf(const PaintStruct& ps, ImageId image, int& view)
    {
        auto* entry = ps.Element->asSmallScenery()->getEntry();
        if (entry == nullptr || !entry->flags.has(SmallSceneryFlag::occupiesFullTile)
            || entry->flags.hasAny(SmallSceneryFlag::occupiesHalfTile, SmallSceneryFlag::isAnimated, SmallSceneryFlag::canWither))
            return nullptr;
        view = int((image.GetIndex() - entry->image) & 3);
        auto [found, isNew] = blocks.try_emplace(entry->image);
        if (isNew)
        {
            int offset = !entry->flags.has(SmallSceneryFlag::vOffsetCentre) ? 15
                : entry->flags.has(SmallSceneryFlag::prohibitWalls)         ? 1
                                                                            : 3;
            found->second = measureBlock(entry->image, offset);
        }
        return found->second ? &*found->second : nullptr;
    }

    void addBlock(Placer& placer, const PaintStruct& ps, const Block& block, int view, Surface surface)
    {
        if (surface == Surface::cutOut && !block.hasGaps)
            surface = Surface::solid;
        placer.always = true;
        Turned middle = turn(ps.MapPos.x + 16, ps.MapPos.y + 16, 0, placer.rotation);
        for (auto& face : block.faces)
        {
            std::vector<Turned> corners;
            std::vector<Point> outline;
            for (auto& c : face)
            {
                Turned t = turn(c.x, c.y, c.z, view);
                corners.push_back({ t.x + middle.x, t.y + middle.y, t.z + ps.Element->getBaseZ() });
                outline.push_back(project(corners.back()));
            }
            auto pixelsFrom = [&](int from) {
                std::vector<Turned> seen;
                for (auto& c : face)
                    seen.push_back(turn(c.x, c.y, c.z, (view + from - placer.rotation) & 3));
                return areaOnScreen(seen);
            };
            if (ownerOf(kLeastOfBlock, pixelsFrom) != placer.rotation || pixelsFrom(placer.rotation) < 1)
                continue;
            size_t next = 0;
            placer.add(outline, surface, [&](Point) { return corners[next++]; });
        }
    }

    bool isFlatRide(const TileElement* element)
    {
        auto* track = element == nullptr ? nullptr : element->asTrack();
        auto* ride = track == nullptr ? nullptr : GetRide(track->getRideIndex());
        return ride != nullptr && ride->getRideTypeDescriptor().flags.has(RtdFlag::isFlatRide);
    }

    bool isEdge(TileElementType type)
    {
        return type == TileElementType::wall || type == TileElementType::surface || type == TileElementType::path;
    }

    constexpr float kLetterDepth = .5f, kBlockDepth = 2;

    // Builds a letter out of blocks, standing out from the board behind it. The corner is its lower left on the board.
    void addBlockLetter(Placer& placer, const BlockLetter& letter, Turned corner)
    {
        enum Shade : uint8_t { below = 245, left = 246, right = 248, front = 251, top = 253 };
        auto filled = [&](int column, int row) {
            return row >= 0 && row < int(letter.rows.size()) && column >= 0 && column < int(letter.rows[size_t(row)].size())
                && letter.rows[size_t(row)][size_t(column)] == '#';
        };
        // Corners go around the outside. Along is to the right, out is towards the viewer.
        auto quad = [&](Shade shade, std::array<Turned, 4> alongOutUp) {
            Face face{ placer.image.WithIndex(plainColour(shade).GetIndex()), Surface::solid, 4, uint32_t(placer.scene.corners.size()) };
            face.always = true;
            face.tileX = int16_t(placer.tile.x / 32), face.tileY = int16_t(placer.tile.y / 32);
            placer.scene.faces.push_back(face);
            for (auto& c : alongOutUp)
            {
                Turned t = turnBack({ corner.x - c.x + placer.lift, corner.y + c.y + placer.lift, corner.z + c.z + placer.lift }, placer.rotation);
                placer.scene.corners.push_back({ t.x, t.y, t.z, 2, 2 });
            }
        };
        int rows = int(letter.rows.size()), columns = 0;
        for (auto row : letter.rows)
            columns = std::max(columns, int(row.size()));
        constexpr float d = kBlockDepth;
        for (int row = 0; row < rows; row++)
            for (int first = 0, last = 0; first < columns; first = last + 1)
            {
                for (last = first; filled(last, row);)
                    last++;
                if (last == first)
                    continue;
                float a = float(first), b = float(last), high = float(letter.above - row), low = high - 1;
                quad(front, { { { a, d, low }, { b, d, low }, { b, d, high }, { a, d, high } } });
                quad(left, { { { a, 0, low }, { a, d, low }, { a, d, high }, { a, 0, high } } });
                quad(right, { { { b, d, low }, { b, 0, low }, { b, 0, high }, { b, d, high } } });
                auto ledge = [&](int beside, auto add) {
                    for (int from = first, to = first; from < last; from = to + 1)
                    {
                        for (to = from; to < last && !filled(to, beside);)
                            to++;
                        if (to > from)
                            add(float(from), float(to));
                    }
                };
                ledge(row - 1, [&](float from, float to) {
                    quad(top, { { { from, d, high }, { to, d, high }, { to, 0, high }, { from, 0, high } } });
                });
                ledge(row + 1, [&](float from, float to) {
                    quad(below, { { { from, 0, low }, { to, 0, low }, { to, d, low }, { from, d, low } } });
                });
            }
    }

    // Two points on the ground under a flat sign: a sign with 3D letters or the banner over a queue.
    struct SignLine
    {
        float x, y, nextX, nextY;
        int direction;
    };
    std::optional<SignLine> signLine(const PaintStruct& ps)
    {
        if (ps.Element == nullptr)
            return std::nullopt;
        float x = ps.MapPos.x + 16.f, y = ps.MapPos.y + 16.f;
        auto along = [&](int direction, float distance) {
            CoordsXY ahead = CoordsDirectionDelta[direction];
            float footX = x + ahead.x / 32.f * distance, footY = y + ahead.y / 32.f * distance;
            return SignLine{ footX, footY, footX + ahead.y, footY + ahead.x, direction };
        };
        if (auto* large = ps.Element->asLargeScenery())
        {
            auto* entry = large->getEntry();
            if (entry != nullptr && entry->scrolling_mode != kScrollingModeNone)
                return along(large->getDirection(), 16);
        }
        if (auto* banner = ps.Element->asBanner())
            return along(banner->getPosition(), 15);
        auto* path = ps.Element->asPath();
        if (path != nullptr && ps.InteractionItem == ViewportInteractionItem::ride)
            return along(path->getQueueBannerDirection(), 15);
        return std::nullopt;
    }

    // The game trims the far edges of a tile above a cliff. In 3D the cliff itself is there.
    bool isCliffTrim(const PaintStruct& ps, ImageId image)
    {
        constexpr uint32_t kFirst = 30, kCount = 6;
        if (ps.InteractionItem != ViewportInteractionItem::terrain || ps.Element == nullptr || ps.Element->asSurface() == nullptr)
            return false;
        auto* edge = ps.Element->asSurface()->getEdgeObject();
        return edge != nullptr && image.GetIndex() - edge->BaseImageId - kFirst < kCount;
    }

    // Pieces of one object must change rotation together, so they share a tile.
    CoordsXY objectTile(const PaintStruct& ps)
    {
        if (ps.InteractionItem == ViewportInteractionItem::entity || ps.Element == nullptr)
            return ps.MapPos;
        if (auto* large = ps.Element->asLargeScenery(); large != nullptr && large->getEntry() != nullptr)
        {
            auto& tiles = large->getEntry()->tiles;
            if (large->getSequenceIndex() < tiles.size())
                return ps.MapPos - CoordsXY{ tiles[large->getSequenceIndex()].offset }.rotate(large->getDirection());
        }
        if (isFlatRide(ps.Element))
            return firstTile(*ps.Element->asTrack(), ps.MapPos);
        return ps.MapPos;
    }

    float layer(const PaintStruct& ps)
    {
        switch (ps.InteractionItem)
        {
            case ViewportInteractionItem::terrain:
                return 0;
            case ViewportInteractionItem::water:
                return .1f;
            case ViewportInteractionItem::footpath:
                return .4f;
            case ViewportInteractionItem::entity:
                return 1.5f;
            default:
                return .8f;
        }
    }

    void addShape(Placer& placer, const Stance& stance, const std::vector<ShapeFace>& faces, int view, bool blended)
    {
        Turned middle = turn(stance.x, stance.y, stance.z, placer.rotation);
        Point centre = project(middle);
        for (auto& f : faces)
        {
            Surface surface = blended ? Surface::transparent : f.kind == ShapeFace::solid ? Surface::solid : Surface::cutOut;
            auto place = [&](const float* c) {
                Turned t = turn(c[0], c[1], c[2], view);
                return Turned{ t.x + middle.x, t.y + middle.y, t.z + middle.z };
            };
            if (f.kind == ShapeFace::upright)
            {
                placer.anchor = place(f.corners.data());
                placer.add(placer.whole(), surface, [&](Point s) { return facing({ s.x - f.u, s.y - f.v }, placer.anchor->x + placer.anchor->y); });
                placer.anchor.reset();
                continue;
            }
            if (placer.sign != nullptr)
            {
                std::vector<Point> outline;
                std::vector<Turned> corners;
                for (size_t i = 0; i + 2 < f.corners.size(); i += 3)
                {
                    corners.push_back(place(&f.corners[i]));
                    outline.push_back(project(corners.back()));
                    if (f.source == ShapeFace::shift)
                        outline.back().x += f.u, outline.back().y += f.v;
                }
                Point o = outline[0], a{ outline[1].x - o.x, outline[1].y - o.y }, b{ outline.back().x - o.x, outline.back().y - o.y };
                float area = a.x * b.y - a.y * b.x;
                if (std::abs(area) < 1)
                    continue;
                Turned from = corners[0], alongA = corners[1], alongB = corners.back();
                placer.always = !stance.turns;
                placer.addLetters(outline, [&](Point s) {
                    float i = ((s.x - o.x) * b.y - (s.y - o.y) * b.x) / area, j = ((s.y - o.y) * a.x - (s.x - o.x) * a.y) / area;
                    return Turned{ from.x + (alongA.x - from.x) * i + (alongB.x - from.x) * j,
                                   from.y + (alongA.y - from.y) * i + (alongB.y - from.y) * j,
                                   from.z + (alongA.z - from.z) * i + (alongB.z - from.z) * j };
                });
                continue;
            }
            Face face{ placer.image, surface, uint8_t(f.corners.size() / 3), uint32_t(placer.scene.corners.size()) };
            face.always = !stance.turns, face.turns = stance.turns;
            face.anchorX = float(stance.x), face.anchorY = float(stance.y);
            face.tileX = int16_t(placer.tile.x / 32), face.tileY = int16_t(placer.tile.y / 32);
            placer.scene.faces.push_back(face);
            for (size_t i = 0; i + 2 < f.corners.size(); i += 3)
            {
                Turned t = place(&f.corners[i]);
                Point s = project(t);
                if (f.source == ShapeFace::shift)
                    s.x += f.u, s.y += f.v;
                if (f.source == ShapeFace::pixel)
                    s = { centre.x + f.u, centre.y + f.v };
                t = { t.x + placer.lift, t.y + placer.lift, t.z + placer.lift };
                float x = t.x - middle.x, y = t.y - middle.y;
                t = turnBack(t, placer.rotation);
                placer.scene.corners.push_back({ t.x, t.y, t.z, s.x - placer.origin.x, s.y - placer.origin.y,
                                                 (y - x) * float(M_SQRT1_2), (x + y) * float(M_SQRT1_2) });
            }
        }
    }

    void addRig(Placer& placer, const Stance& stance, const Rig& rig, const RigPiece& piece, int moment, bool blended)
    {
        Turned middle = turn(stance.x, stance.y, stance.z, placer.rotation);
        for (auto& part : piece.parts)
            for (auto& place : part.places)
            {
                const RigPose& p = place[std::min(size_t(moment), place.size() - 1)];
                for (auto& f : part.faces)
                {
                    std::vector<Turned> at;
                    for (auto& [x, y, z, u, v] : f.corners)
                        at.push_back(turnBack({ p[0] * x + p[1] * y + p[2] * z + p[3] + middle.x,
                                                p[4] * x + p[5] * y + p[6] * z + p[7] + middle.y,
                                                p[8] * x + p[9] * y + p[10] * z + p[11] + middle.z },
                                              placer.rotation));
                    Turned a{ at[1].x - at[0].x, at[1].y - at[0].y, (at[1].z - at[0].z) * kTrueHeight };
                    Turned b{ at[2].x - at[0].x, at[2].y - at[0].y, (at[2].z - at[0].z) * kTrueHeight };
                    Turned normal{ a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x };
                    float length = std::sqrt(normal.x * normal.x + normal.y * normal.y + normal.z * normal.z);
                    float light = (normal.x * rig.sunX + normal.y * rig.sunY + normal.z * rig.sunZ) / length;
                    uint32_t picture = rigPicture(f.texture, rig.sunSteps * std::max(light, 0.f));
                    Face face{ placer.image.WithIndex(picture),
                               blended ? Surface::transparent : f.cutOut ? Surface::cutOut : Surface::solid,
                               uint8_t(at.size()), uint32_t(placer.scene.corners.size()) };
                    face.always = true;
                    face.anchorX = float(stance.x), face.anchorY = float(stance.y);
                    face.tileX = int16_t(placer.tile.x / 32), face.tileY = int16_t(placer.tile.y / 32);
                    placer.scene.faces.push_back(face);
                    for (size_t i = 0; i < at.size(); i++)
                        placer.scene.corners.push_back({ at[i].x, at[i].y, at[i].z, f.corners[i][3], f.corners[i][4], 0, 0 });
                }
            }
    }

    bool addTrack(Placer& placer, const PaintStruct& ps, ImageId image)
    {
        if (ps.InteractionItem != ViewportInteractionItem::ride || ps.Element == nullptr || ps.Element->asTrack() == nullptr)
            return false;
        auto& track = *ps.Element->asTrack();
        auto* ride = GetRide(track.getRideIndex());
        if (ride == nullptr)
            return false;
        auto* faces = trackFaces(*ride, track, image.GetIndex(), (track.getDirection() + placer.rotation) & 3);
        if (faces == nullptr)
            return false;
        auto& start = TrackMetadata::GetTrackElementDescriptor(track.getTrackType()).sequenceData.sequences[track.getSequenceIndex()].clearance;
        CoordsXY first = firstTile(track, ps.MapPos) + CoordsXY{ 16, 16 };
        int height = track.getBaseZ() - start.z;
        for (auto& f : *faces)
        {
            Face face{ placer.image, f.surface, uint8_t(f.corners.size()), uint32_t(placer.scene.corners.size()) };
            face.always = true;
            face.tileX = int16_t(placer.tile.x / 32), face.tileY = int16_t(placer.tile.y / 32);
            placer.scene.faces.push_back(face);
            for (Corner c : f.corners)
            {
                Turned t = turn(c.x, c.y, c.z, track.getDirection());
                c.x = t.x + first.x, c.y = t.y + first.y, c.z = t.z + height;
                placer.scene.corners.push_back(c);
            }
        }
        return true;
    }

    // The car's level pictures cover its shape however the car stands, so what is up follows the car and not the light.
    struct Car
    {
        const Vehicle* vehicle;
        Stance stance;
        const CarEntry* entry;
        uint32_t picture(int view) const
        {
            return spins() || floats() ? entry->baseImageId : entry->getSpriteOffset(SpriteGroupType::slopeFlat, view * 8, 0);
        }
        bool spins() const { return entry->paintStyle == VehiclePaintStyle::spinningCars; }
        bool floats() const { return entry->paintStyle == VehiclePaintStyle::riverRapids; }
        // Riders of a spinning car sit across from each other in twos, and one picture shows both sides.
        ImageId riders(int view, uint32_t row) const
        {
            if (floats())
                return ImageId(picture(view) + raftRiders(row, view), vehicle->peep_tshirt_colours[row * 2], vehicle->peep_tshirt_colours[row * 2 + 1]);
            uint32_t quarter = uint32_t(view) + row;
            uint32_t stroke = row == 0 && entry->flags.has(CarEntryFlag::hasRiderAnimation) ? vehicle->animation_frame : 0;
            uint32_t image = picture(view) + (spins() ? 183 * (1 + quarter % 2) : entry->numCarImages * (row + 1 + stroke));
            uint32_t swap = spins() && quarter % 4 >= 2 ? 1 : 0;
            return ImageId(image, vehicle->peep_tshirt_colours[row * 2 + swap], vehicle->peep_tshirt_colours[row * 2 + 1 - swap]);
        }
    };

    std::optional<Car> shapedCar(const EntityBase* entity)
    {
        if (entity == nullptr || entity->type != EntityType::vehicle)
            return {};
        auto* vehicle = static_cast<const Vehicle*>(entity);
        auto* ride = vehicle->GetRide();
        auto* kind = vehicle->GetRideEntry();
        if (ride == nullptr || kind == nullptr || isTower(*ride) || vehicle->IsCableLift()
            || vehicle->flags.hasAny(VehicleFlag::crashed, VehicleFlag::carIsInverted)
            || vehicle->vehicle_type >= std::size(kind->Cars))
            return {};
        Car car{ vehicle, {}, &kind->Cars[vehicle->vehicle_type] };
        // The game draws nothing for the vehicle of a flat ride. The ride's own track paints it.
        if (car.entry->paintStyle == VehiclePaintStyle::flatRideOrCarRide)
            return {};
        car.stance.object = GetContext()->GetObjectManager().GetLoadedObject(ObjectType::ride, ride->subtype);
        if (car.stance.object == nullptr || shapePicture(car.stance, car.picture(0), 0) == nullptr)
            return {};
        return car;
    }

    ViewportFlags viewed{ ViewportFlag::transparentBackground };

    const RigPiece* rigPieceOf(const Rig& rig, const std::string& picture, int& moment)
    {
        for (auto& piece : rig.pieces)
            if (auto found = piece.moments.find(picture); found != piece.moments.end())
                return moment = found->second, &piece;
        return nullptr;
    }

    void addCarRig(Scene& scene, const Vehicle& vehicle, const Pose& pose, ImageId image, const Rig& rig, const RigPiece& piece, int moment)
    {
        for (auto& part : piece.parts)
            for (auto& place : part.places)
            {
                const RigPose& p = place[std::min(size_t(moment), place.size() - 1)];
                for (auto& f : part.faces)
                {
                    uint32_t first = uint32_t(scene.corners.size());
                    std::array<Turned, 3> at;
                    for (size_t i = 0; i < f.corners.size(); i++)
                    {
                        auto& [cx, cy, cz, u, v] = f.corners[i];
                        auto [x, y, z] = pose(p[0] * cx + p[1] * cy + p[2] * cz + p[3], p[4] * cx + p[5] * cy + p[6] * cz + p[7],
                                              p[8] * cx + p[9] * cy + p[10] * cz + p[11]);
                        if (i < 3)
                            at[i] = { float(x), float(y), float(z) * kTrueHeight };
                        scene.corners.push_back({ vehicle.x + x, vehicle.y + y, vehicle.z + z, u, v, 0, 0 });
                    }
                    Turned a{ at[1].x - at[0].x, at[1].y - at[0].y, at[1].z - at[0].z };
                    Turned b{ at[2].x - at[0].x, at[2].y - at[0].y, at[2].z - at[0].z };
                    Turned n{ a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x };
                    float light = (n.x * rig.sunX + n.y * rig.sunY + n.z * rig.sunZ) / std::sqrt(n.x * n.x + n.y * n.y + n.z * n.z);
                    Face face{ image.WithIndex(rigPicture(f.texture, std::round(rig.sunSteps * std::max(light, 0.f)))),
                               f.cutOut ? Surface::cutOut : Surface::solid, uint8_t(f.corners.size()), first };
                    face.what = uint8_t(ViewportInteractionItem::entity);
                    face.always = true;
                    face.anchorX = float(vehicle.x), face.anchorY = float(vehicle.y);
                    face.tileX = int16_t(vehicle.x / 32), face.tileY = int16_t(vehicle.y / 32);
                    scene.faces.push_back(face);
                }
            }
    }

    void fade(Scene& scene, size_t firstFace)
    {
        for (size_t i = firstFace; i < scene.faces.size(); i++)
        {
            scene.faces[i].seeThrough = true;
            if (scene.faces[i].surface != Surface::transparent)
                scene.faces[i].surface = Surface::faint;
        }
    }

    void addCar(Scene& scene, const Car& car, bool cut)
    {
        bool tinted = cut || viewed.has(ViewportFlag::hideVehicles);
        if (tinted && viewed.has(ViewportFlag::invisibleVehicles))
            return;
        size_t firstFace = scene.faces.size();
        auto& vehicle = *car.vehicle;
        Pose pose = poseOf(vehicle, leanOf(car.stance));
        uint32_t frame = car.entry->flags.has(CarEntryFlag::hasVehicleAnimation) ? vehicle.animation_frame : 0;
        auto* rig = gRigLook == RigLook::off ? nullptr : rigOf(*car.stance.object);
        auto addPicture = [&](ImageId image, int view) {
            std::string name = pictureName(car.stance, image.GetIndex() + frame);
            bool isRider = image.GetIndex() != car.picture(view);
            if (rig != nullptr && rig->replaced.contains(name) && !(isRider && (car.spins() || car.floats())))
            {
                int moment = 0;
                if (auto* piece = view == 0 ? rigPieceOf(*rig, name, moment) : nullptr)
                    addCarRig(scene, vehicle, pose, image, *rig, *piece, moment);
                return;
            }
            auto* picture = shapePicture(car.stance, image.GetIndex(), view);
            image = image.WithIndexOffset(frame);
            auto* g1 = GfxGetG1Element(image);
            if (picture == nullptr || g1 == nullptr)
                return;
            for (auto& f : *picture->faces)
            {
                Surface surface = f.kind == ShapeFace::solid ? Surface::solid : Surface::cutOut;
                Face face{ image, surface, uint8_t(f.corners.size() / 3),
                           uint32_t(scene.corners.size()) };
                face.what = uint8_t(ViewportInteractionItem::entity);
                face.always = true;
                face.anchorX = float(vehicle.x), face.anchorY = float(vehicle.y);
                face.tileX = int16_t(vehicle.x / 32), face.tileY = int16_t(vehicle.y / 32);
                scene.faces.push_back(face);
                for (size_t i = 0; i + 2 < f.corners.size(); i += 3)
                {
                    const float* c = &f.corners[i];
                    Point s = project(turn(c[0], c[1], c[2], view));
                    if (f.source == ShapeFace::shift)
                        s.x += f.u, s.y += f.v;
                    if (f.source == ShapeFace::pixel)
                        s = { f.u, f.v };
                    auto [x, y, z] = pose(c[0], c[1], c[2]);
                    scene.corners.push_back({ vehicle.x + x, vehicle.y + y, vehicle.z + z, s.x - g1->xOffset, s.y - g1->yOffset,
                                              (y - x) * float(M_SQRT1_2), (x + y) * float(M_SQRT1_2) });
                }
            }
        };
        for (int view = 0; view < 4; view++)
        {
            uint32_t base = car.picture(view);
            addPicture(vehicle.isGhost() ? ImageId(base).WithRemap(FilterPaletteID::paletteGhost)
                                         : ImageId(base, vehicle.colours.Body, vehicle.colours.Trim, vehicle.colours.Tertiary),
                       view);
            for (uint32_t row = 0; row < 8 && row < car.entry->numSeatingRows && vehicle.num_peeps > row * 2; row++)
                addPicture(car.riders(view, row), view);
        }
        if (tinted)
            fade(scene, firstFace);
    }

    void addSprite(Scene& scene, const PaintStruct& ps, ImageId image, ScreenCoordsXY at, float lift, int rotation)
    {
        auto* g1 = GfxGetG1Element(image);
        if (g1 == nullptr || g1->width <= 0 || g1->height <= 0)
            return;
        Placer placer{ scene,
                       rotation,
                       image,
                       { float(at.x + g1->xOffset), float(at.y + g1->yOffset) },
                       float(g1->width),
                       float(g1->height),
                       lift,
                       objectTile(ps) };
        std::optional<ScrollingSign> sign;
        if (isScrollingText(image.GetIndex()))
        {
            sign = scrollingSign(ps, rotation);
            if (!sign)
                return;
            placer.sign = &*sign;
        }
        Stance stance = stanceOf(ps, rotation);
        int view = (stance.direction + rotation) & 3;
        auto follow = [&](int x, int y) {
            Point middle = project(turn(stance.x, stance.y, stance.z, rotation));
            int across = int(std::lround(at.x - middle.x)) - x, down = int(std::lround(at.y - middle.y)) - y;
            int along = view < 2 ? -across : across;
            Turned moved = turn(along, 0, 0, stance.direction);
            stance.x += int(moved.x), stance.y += int(moved.y);
            stance.z += int(std::floor((view == 0 || view == 3 ? along : -along) / 2.f)) - down;
        };
        if (auto* rig = stance.object == nullptr || gRigLook == RigLook::off
                ? nullptr
                : rigOf(*stance.object))
        {
            std::string name = pictureName(stance, image.GetIndex());
            if (rig->replaced.contains(name))
            {
                if (view != 0)
                    return;
                for (auto& piece : rig->pieces)
                    if (auto moment = piece.moments.find(name); moment != piece.moments.end() && piece.sequence == stance.sequence)
                    {
                        if (piece.moves)
                            follow(piece.x, piece.y);
                        addRig(placer, stance, *rig, piece, moment->second, image.IsBlended());
                        break;
                    }
                return;
            }
        }
        if (auto* picture = shapePicture(stance, image.GetIndex(), view))
        {
            placer.lift -= layer(ps);
            if (picture->moves)
                follow(picture->x, picture->y);
            if (picture->sequence == stance.sequence)
                addShape(placer, stance, *picture->faces, view, image.IsBlended());
            return;
        }
        if (addTrack(placer, ps, image))
            return;
        if (isSupport(image.GetIndex()))
        {
            auto* support = supportPicture(image.GetIndex(), rotation);
            if (support == nullptr)
                return;
            Stance foot;
            foot.x = support->sequence == 0 ? ps.MapPos.x : ps.Bounds.x;
            foot.y = support->sequence == 0 ? ps.MapPos.y : ps.Bounds.y;
            foot.z = (foot.x + foot.y) / 2 - at.y;
            if (rotation != 0 || support->sequence == 2)
            {
                foot.z = ps.Bounds.z;
                int middle = at.y + foot.z;
                Turned t = turnBack({ middle - at.x / 2.f, middle + at.x / 2.f, 0 }, rotation);
                foot.x = int(std::lround(t.x)), foot.y = int(std::lround(t.y));
            }
            placer.lift -= layer(ps);
            addShape(placer, foot, *support->faces, 0, image.IsBlended());
            return;
        }
        Surface surface = image.IsBlended() ? Surface::transparent : Surface::cutOut;
        auto& b = ps.Bounds;
        Turned back = turn(b.x, b.y, b.z, rotation), front = turn(b.x_end, b.y_end, b.z_end, rotation);
        float sizeX = std::abs(front.x - back.x), sizeY = std::abs(front.y - back.y), sizeZ = b.z_end - b.z;
        float middle = (front.x + front.y + back.x + back.y) / 2;
        auto turnAbout = [&](float x, float y) { placer.anchor = turn(x, y, 0, rotation); };
        // Seen from the front in rotation 0 and from behind in rotation 2. The other two would show the same again.
        auto isTwice = [&] { return placer.always = true, (rotation & 1) != 0; };
        auto stand = [&](float sum) { placer.add(placer.whole(), surface, [&](Point s) { return facing(s, sum); }); };
        auto lie = [&](Plane plane) { placer.add(placer.whole(), surface, [&](Point s) { return onPlane(s, plane); }); };

        if (ps.InteractionItem == ViewportInteractionItem::entity)
        {
            if (auto car = shapedCar(ps.Entity); car && pictureName(car->stance, image.GetIndex())[0] == 'o')
                return;
            turnAbout(ps.Entity->x, ps.Entity->y);
            auto at3 = turn(ps.Entity->x, ps.Entity->y, 0, rotation);
            stand(at3.x + at3.y);
            return;
        }
        auto type = ps.Element == nullptr ? TileElementType::banner : ps.Element->getType();
        if (type == TileElementType::smallScenery)
            if (auto* block = blockOf(ps, image, view))
            {
                addBlock(placer, ps, *block, view, surface);
                return;
            }
        if (type == TileElementType::surface)
        {
            // Cliffs are painted 30 units into the tile, but stand on its edge at 32.
            Turned centre = turn(ps.MapPos.x + 16, ps.MapPos.y + 16, 0, rotation);
            float aside = at.x - (centre.y - centre.x);
            if (std::abs(aside) == 30)
            {
                if (isTwice())
                    return;
                placer.add(placer.whole(), surface, [&](Point s) {
                    if (s.y > placer.origin.y)
                        s.y += kIntoGround;
                    return aside < 0 ? onSameX(s, centre.x + 16) : onSameY(s, centre.y + 16);
                });
                return;
            }
        }
        if (auto line = signLine(ps))
        {
            // The front shows in two rotations and so does the back. Keep the one of each that is lit brightly.
            placer.always = true;
            if (((line->direction + rotation) & 1) == 0)
                return;
            Turned on = turn(line->x, line->y, 0, rotation), next = turn(line->nextX, line->nextY, 0, rotation);
            bool sameX = std::abs(on.x - next.x) < 1;
            if (auto letter = image.GetIndex() == ps.image_id.GetIndex() ? std::nullopt : blockLetter(ps, image.GetIndex()))
            {
                size_t width = 0;
                for (auto row : letter->rows)
                    width = std::max(width, row.size());
                Point foot{ float(at.x), float(at.y) };
                if (letter->halfLower)
                    foot.y -= .5f;
                Turned corner = onSameY(foot, on.y + kBlockDepth);
                corner.y = on.y;
                if (letter->vertical)
                    corner.x += float(width) / 2;
                placer.lift = layer(ps);
                addBlockLetter(placer, *letter, corner);
                return;
            }
            if (placer.sign != nullptr)
                placer.lift += kLetterDepth;
            placer.add(placer.whole(), surface, [&](Point s) { return sameX ? onSameX(s, on.x) : onSameY(s, on.y); });
            return;
        }
        std::optional<Plane> path;
        bool ofFlatRide = isFlatRide(ps.Element);
        if (!ofFlatRide && type == TileElementType::track && ps.InteractionItem == ViewportInteractionItem::ride
            && std::min({ sizeX, sizeY, sizeZ }) <= 4 && std::max(sizeX, sizeY) > 8)
            path = trackSurface(ps, *ps.Element->asTrack(), rotation);
        if (path && std::abs(path->slopeX + path->slopeY - 1) > kLeastFacing)
            lie(*path);
        else if (type == TileElementType::surface && sizeX >= 30 && sizeY >= 30)
        {
            bool water = ps.InteractionItem == ViewportInteractionItem::water;
            auto* ground = ps.Element->asSurface();
            bool onWater = !water && b.z != ground->getBaseZ();
            auto tile = slopedTile(ps.MapPos, b.z + onWater, water ? 0 : slopeShownAt(*ground, b.z), rotation);
            // Highlights, grid lines and land rights have gaps that show the land.
            bool overlay = water || image.IsBlended() || image.IsRemap() || image != ps.image_id || onWater;
            addGround(placer, tile, overlay ? surface : Surface::solid);
        }
        else if (type == TileElementType::path && ps.Element->asPath()->isSloped() && sizeX >= 20 && sizeY >= 20 && sizeZ < 20)
        {
            placer.always = true;
            if (rotation != 0)
                return;
            CoordsXY ahead = CoordsDirectionDelta[ps.Element->asPath()->getSlopeDirection()];
            Turned way = turn(ahead.x / 32.f, ahead.y / 32.f, 0, rotation);
            Turned centre = turn(ps.MapPos.x + 16, ps.MapPos.y + 16, 0, rotation);
            float slopeX = way.x / 2, slopeY = way.y / 2;
            lie({ ps.Element->getBaseZ() + 8 - slopeX * centre.x - slopeY * centre.y, slopeX, slopeY });
        }
        else if (sizeZ <= 4 && (sizeX > 4 || sizeY > 4))
        {
            if (ofFlatRide || (type == TileElementType::path && ps.InteractionItem == ViewportInteractionItem::footpath))
            {
                placer.always = true;
                if (rotation != 0)
                    return;
            }
            Plane plane = type == TileElementType::track && !ofFlatRide ? trackPlane(ps, *ps.Element->asTrack(), rotation)
                                                         : Plane{ float(b.z), 0, 0 };
            if (plane.slopeX + plane.slopeY > kSteepestAway)
                stand(middle);
            else
                lie(plane);
        }
        else if (std::min(sizeX, sizeY) <= 4 && std::max(sizeX, sizeY) > 4 && (ofFlatRide || isEdge(type)) && isTwice())
            return;
        else if (sizeX <= 4 && sizeY > 4)
            placer.add(placer.whole(), surface, [&](Point s) { return onSameX(s, front.x); });
        else if (sizeY <= 4 && sizeX > 4)
            placer.add(placer.whole(), surface, [&](Point s) { return onSameY(s, front.y); });
        else if (type == TileElementType::smallScenery || (sizeX <= 4 && sizeY <= 4))
        {
            auto* entry = type == TileElementType::smallScenery ? ps.Element->asSmallScenery()->getEntry() : nullptr;
            if (entry != nullptr ? entry->flags.has(SmallSceneryFlag::isTree) || !entry->flags.has(SmallSceneryFlag::occupiesFullTile)
                                 : type == TileElementType::path)
                turnAbout((b.x + b.x_end) / 2.f, (b.y + b.y_end) / 2.f);
            stand(middle);
        }
        else
            placer.onBox(front, surface);
    }

    // The game paints see-through supports as a shade without colours. These are the supports of the tile, to paint
    // as usual and then make faint.
    std::set<std::tuple<uint32_t, int, int>> faintSupports;

    std::tuple<uint32_t, int, int> placed(const PaintStruct& ps)
    {
        return { ps.image_id.GetIndex(), ps.ScreenPos.x, ps.ScreenPos.y };
    }

    void noteSupports(const PaintSession& session)
    {
        if (session.QuadrantBackIndex == UINT32_MAX)
            return;
        const auto shade = ImageId(0).WithTransparency(FilterPaletteID::paletteDarken1);
        for (uint32_t q = session.QuadrantBackIndex; q <= session.QuadrantFrontIndex; q++)
            for (auto* head = session.Quadrants[q]; head != nullptr; head = head->NextQuadrantEntry)
                for (auto* ps = head; ps != nullptr; ps = ps->Children)
                    if (ps->image_id.WithIndex(0) == shade)
                        faintSupports.insert(placed(*ps));
    }

    void addAll(Scene& scene, PaintSession& session)
    {
        if (session.QuadrantBackIndex == UINT32_MAX)
            return;
        for (uint32_t q = session.QuadrantBackIndex; q <= session.QuadrantFrontIndex; q++)
            for (auto* head = session.Quadrants[q]; head != nullptr; head = head->NextQuadrantEntry)
            {
                auto visible = GetPaintStructVisibility(head, viewed);
                if (visible == VisibilityKind::hidden)
                    continue;
                bool tinted = visible == VisibilityKind::partial;
                float lift = layer(*head);
                size_t firstFace = scene.faces.size();
                for (auto* ps = head; ps != nullptr; ps = ps->Children)
                {
                    size_t firstOfSprite = scene.faces.size();
                    addSprite(scene, *ps, ps->image_id, ps->ScreenPos, lift, session.CurrentRotation);
                    if (!faintSupports.empty() && faintSupports.contains(placed(*ps)))
                        fade(scene, firstOfSprite);
                    lift += .05f;
                    if (ps->Children != nullptr)
                        continue;
                    for (auto* extra = ps->Attached; extra != nullptr; extra = extra->NextEntry, lift += .05f)
                        if (!extra->IsMasked && !isCliffTrim(*ps, extra->image_id))
                            addSprite(
                                scene, *ps, extra->image_id, ps->ScreenPos + extra->RelativePos, lift, session.CurrentRotation);
                }
                for (size_t i = firstFace; i < scene.faces.size(); i++)
                {
                    scene.faces[i].what = uint8_t(head->InteractionItem);
                    scene.faces[i].seeThrough = head->InteractionItem == ViewportInteractionItem::terrain
                        && scene.faces[i].surface == Surface::transparent;
                    scene.faces[i].ghost = head->InteractionItem != ViewportInteractionItem::entity && head->Element != nullptr
                        && head->Element->isGhost();
                }
                if (tinted)
                    fade(scene, firstFace);
            }
    }

    template<typename F>
    void record(Scene& scene, int rotation, F paint)
    {
        RenderTarget everywhere;
        everywhere.x = everywhere.y = everywhere.cullingX = everywhere.cullingY = -(1 << 20);
        everywhere.width = everywhere.height = everywhere.cullingWidth = everywhere.cullingHeight = 1 << 21;
        auto flags = viewed;
        faintSupports.clear();
        if (viewed.has(ViewportFlag::hideSupports) && !viewed.has(ViewportFlag::invisibleSupports))
        {
            auto* shaded = PaintSessionAlloc(everywhere, viewed, rotation);
            paint(*shaded);
            noteSupports(*shaded);
            PaintSessionFree(shaded);
            flags.unset(ViewportFlag::hideSupports);
        }
        auto* session = PaintSessionAlloc(everywhere, flags, rotation);
        paint(*session);
        addAll(scene, *session);
        PaintSessionFree(session);
    }
}

bool isCutAway(int tileX, int tileY, int z)
{
    int x = tileX * 32, y = tileY * 32;
    return viewed.has(ViewportFlag::clipView)
        && (z > gClipHeight * kCoordsZStep || x < gClipSelectionA.x || x > gClipSelectionB.x || y < gClipSelectionA.y || y > gClipSelectionB.y);
}

void setView(uint32_t flags)
{
    viewed.holder = flags;
    viewed.set(ViewportFlag::transparentBackground);
    if (viewed.has(ViewportFlag::undergroundInside))
        viewed.set(ViewportFlag::hideBase); // else the game paints a second floor, which would cover what is below
}

void addTile(Scene& scene, int tileX, int tileY, int rotation)
{
    record(scene, rotation, [&](PaintSession& s) { TileElementPaintSetup(s, { tileX * 32, tileY * 32 }); });
}

void addEntities(Scene& scene, int tileX, int tileY, int rotation, const float eye[2])
{
    // Guests and vehicles are drawn from up to 32 directions, so turn each by what the rotation leaves over.
    static std::vector<std::pair<EntityBase*, uint8_t>> turned;
    turned.clear();
    CoordsXY at{ tileX * 32, tileY * 32 };
    for (auto* e : EntityTileList<EntityBase>(at))
    {
        if (e->type != EntityType::guest && e->type != EntityType::staff && e->type != EntityType::vehicle)
            continue;
        float angle = std::atan2(eye[1] - e->y, eye[0] - e->x) * 16 / float(M_PI) - 4 - 8 * rotation;
        turned.push_back({ e, e->orientation });
        e->orientation = uint8_t((e->orientation + int(std::lround(angle))) & 31);
    }
    if (EntityTileList<EntityBase>(at).begin() != EntityTileList<EntityBase>(at).end())
        record(scene, rotation, [&](PaintSession& s) { EntityPaintSetup(s, at); });
    for (auto [e, before] : turned)
        e->orientation = before;
    for (auto [e, before] : turned)
        if (auto car = shapedCar(e))
        {
            bool cut = isCutAway(tileX, tileY, e->z);
            if (!cut || viewed.has(ViewportFlag::clipViewSeeThrough))
                addCar(scene, *car, cut);
        }
}

SpritePixels spritePixels(uint32_t image)
{
    if (auto own = isRigPicture(image) ? rigPixels(image) : ownPicture(image))
        return *own;
    auto* g1 = GfxGetG1Element(image);
    SpritePixels out{ g1->width, g1->height, std::vector<uint8_t>(size_t(g1->width) * g1->height) };
    RenderTarget rt;
    rt.bits = reinterpret_cast<PaletteIndex*>(out.indices.data());
    rt.width = rt.cullingWidth = out.width;
    rt.height = rt.cullingHeight = out.height;
    GfxDrawSpriteSoftware(rt, ImageId(image), { -g1->xOffset, -g1->yOffset });
    return out;
}

void recolour(ImageId image, uint8_t out[256])
{
    for (int i = 0; i < 256; i++)
        out[i] = uint8_t(i);
    auto range = [&](int first, int colour) {
        auto map = GetPaletteMapForColour(static_cast<FilterPaletteID>(colour));
        for (int i = 0; map.has_value() && i < 12; i++)
            out[first + i] = uint8_t((*map)[size_t(243 + i)]);
    };
    if (image.HasSecondary())
    {
        range(243, int(image.GetPrimary()));
        range(202, int(image.GetSecondary()));
        if (image.HasTertiary())
            range(46, int(image.GetTertiary()));
    }
    else if (auto map = GetPaletteMapForColour(static_cast<FilterPaletteID>(image.GetRemap())); map.has_value())
        for (int i = 0; i < 256; i++)
            out[i] = uint8_t((*map)[size_t(i)]);
}

namespace
{
    std::unordered_map<uint32_t, SpritePixels> kept;

    bool opaqueAt(uint32_t image, float u, float v)
    {
        if (kept.size() > 4000)
            kept.clear();
        auto found = kept.find(image);
        if (found == kept.end())
            found = kept.emplace(image, spritePixels(image)).first;
        auto& sprite = found->second;
        int x = int(std::floor(u)), y = int(std::floor(v));
        return x >= 0 && y >= 0 && x < sprite.width && y < sprite.height && sprite.indices[size_t(y) * sprite.width + x] != 0;
    }
}

void forgetPictures()
{
    blocks.clear();
    forgetShapes();
    forgetTracks();
    kept.clear();
}

void turnToEye(const Face& face, Corner& c, const float eye[2])
{
    float x = eye[0] - face.anchorX, y = eye[1] - face.anchorY, length = std::max(std::hypot(x, y), 1e-3f);
    x /= length, y /= length;
    c.x = face.anchorX + c.ahead * x - c.side * y, c.y = face.anchorY + c.ahead * y + c.side * x;
}

float meetTile(const float o[3], const float d[3], const float eye[2], int tileX, int tileY, int rotation, Reach reach, uint8_t& met)
{
    bool groundOnly = reach == Reach::ground;
    static Scene scene;
    scene.clear();
    addTile(scene, tileX, tileY, rotation);
    size_t ofRotation = scene.faces.size();
    for (int other : { 0, 1, 2, 3 })
        if (other != rotation)
            addTile(scene, tileX, tileY, other);
    size_t ofTile = scene.faces.size();
    if (reach == Reach::everything)
        addEntities(scene, tileX, tileY, rotation, eye);
    float nearest = -1;
    for (auto& f : scene.faces)
    {
        auto what = ViewportInteractionItem(f.what);
        size_t number = size_t(&f - scene.faces.data());
        if (f.ghost || (f.seeThrough && !groundOnly) || (number >= ofRotation && number < ofTile && !f.always)
            || (groundOnly && what != ViewportInteractionItem::terrain && what != ViewportInteractionItem::water
                && what != ViewportInteractionItem::footpath))
            continue;
        Corner* c = &scene.corners[f.first];
        for (int i = 0; f.turns && i < f.count; i++)
            turnToEye(f, c[i], eye);
        for (int i = 2; i < f.count; i++)
        {
            auto &a = c[0], &b = c[i - 1], &e = c[i];
            float ux = b.x - a.x, uy = b.y - a.y, uz = b.z - a.z, vx = e.x - a.x, vy = e.y - a.y, vz = e.z - a.z;
            float px = d[1] * vz - d[2] * vy, py = d[2] * vx - d[0] * vz, pz = d[0] * vy - d[1] * vx;
            float det = ux * px + uy * py + uz * pz;
            if (std::abs(det) < 1e-9f || (f.always && det < 0))
                continue;
            float tx = o[0] - a.x, ty = o[1] - a.y, tz = o[2] - a.z;
            float s = (tx * px + ty * py + tz * pz) / det;
            float qx = ty * uz - tz * uy, qy = tz * ux - tx * uz, qz = tx * uy - ty * ux;
            float r = (d[0] * qx + d[1] * qy + d[2] * qz) / det;
            if (s < 0 || r < 0 || s + r > 1)
                continue;
            float t = (vx * qx + vy * qy + vz * qz) / det;
            if (t <= 0 || (nearest >= 0 && t >= nearest))
                continue;
            float u = a.u + s * (b.u - a.u) + r * (e.u - a.u), v = a.v + s * (b.v - a.v) + r * (e.v - a.v);
            if (f.surface == Surface::solid || opaqueAt(f.image.GetIndex(), u, v))
                nearest = t, met = f.what;
            break;
        }
    }
    return nearest;
}
