#include "track.h"

#include "platform.h"
#include "pose.h"
#include "shapes.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <map>
#include <openrct2/drawing/Drawing.Sprite.h>
#include <openrct2/drawing/Drawing.h>
#include <openrct2/drawing/G1Element.h>
#include <openrct2/drawing/RenderTarget.h>
#include <openrct2/interface/Viewport.h>
#include <openrct2/paint/tile_element/Paint.TileElement.h>
#include <openrct2/ride/Ride.h>
#include <openrct2/ride/RideData.h>
#include <openrct2/ride/Track.h>
#include <openrct2/ride/TrackData.h>
#include <openrct2/ride/TrackPaint.h>
#include <openrct2/ride/TrackStyle.h>
#include <openrct2/ride/ted/TrackElementDescriptor.h>
#include <openrct2/world/Map.h>
#include <openrct2/world/tile_element/TileElement.h>
#include <openrct2/world/tile_element/TrackElement.h>
#include <openrct2/ride/Angles.h>
#include <openrct2/ride/Vehicle.h>
#include <openrct2/ride/VehicleSubpositionData.h>
#include <optional>
#include <sstream>
#include <string>
#include <unordered_map>

using namespace OpenRCT2;
using namespace OpenRCT2::Drawing;

constexpr int kStage = 64 * 32, kStageHeight = 1024; // any spot with room around it

std::vector<PieceSprite> paintPiece(const Ride& ride, const TrackElement& track, int direction, int rotation)
{
    std::vector<PieceSprite> out;
    auto type = track.getTrackType();
    auto& sequences = TrackMetadata::GetTrackElementDescriptor(type).sequenceData;
    auto& rtd = GetRideTypeDescriptor(track.getRideType());
    bool inverted = track.isInverted() && rtd.flags.has(RtdFlag::hasInvertedVariant);
    auto drawer = getTrackDrawerEntry(rtd, inverted, trackTypeIsCovered(type));
    auto paint = GetTrackPaintFunction(drawer.trackStyle, uncoverTrackType(type));

    RenderTarget everywhere;
    everywhere.x = everywhere.y = everywhere.cullingX = everywhere.cullingY = -(1 << 20);
    everywhere.width = everywhere.height = everywhere.cullingWidth = everywhere.cullingHeight = 1 << 21;
    auto* session = PaintSessionAlloc(everywhere, { ViewportFlag::transparentBackground }, uint8_t(rotation));
    std::vector<TileElement> elements(sequences.numSequences, *reinterpret_cast<const TileElement*>(&track));
    session->TrackColours = session->SupportColours = ImageId(0, Colour::black, Colour::black);
    for (size_t i = 0; i < elements.size(); i++)
    {
        auto& clearance = sequences.sequences[i].clearance;
        auto at = CoordsXY{ clearance.x, clearance.y }.rotate(direction) + CoordsXY{ kStage, kStage };
        int height = kStageHeight + clearance.z;
        auto& element = *elements[i].asTrack();
        element.setSequenceIndex(uint8_t(i));
        elements[i].setDirection(uint8_t(direction));
        elements[i].setBaseZ(height);
        PaintUtilSetSegmentSupportHeight(*session, kSegmentsAll, 0xFFFF, 0);
        PaintUtilForceSetGeneralSupportHeight(*session, -1, 0);
        session->Flags = 0;
        session->WaterHeight = 0xFFFF;
        session->LeftTunnels.clear(), session->RightTunnels.clear();
        session->MapPosition = at;
        session->SpritePosition = at
            + CoordsXY{ rotation == 1 || rotation == 2 ? kCoordsXYStep : 0, rotation == 2 || rotation == 3 ? kCoordsXYStep : 0 };
        session->PathElementOnSameHeight = session->TrackElementOnSameHeight = nullptr;
        session->CurrentlyDrawnTileElement = &elements[i];
        session->InteractionType = ViewportInteractionItem::ride;
        paint(*session, ride, uint8_t(i), uint8_t((direction + rotation) & 3), height, element, drawer.supportType);
    }
    PaintSessionArrange(*session);
    auto origin = Translate3DTo2DWithZ(rotation, { kStage + 16, kStage + 16, kStageHeight });
    auto add = [&](const PaintStruct& ps, ImageId image, ScreenCoordsXY at) {
        auto* g1 = GfxGetG1Element(image);
        if (g1 == nullptr || g1->width <= 0 || g1->height <= 0 || ps.Element == nullptr || ps.Element->asTrack() == nullptr)
            return;
        out.push_back({ image, ps.Element->asTrack()->getSequenceIndex(), at.x + g1->xOffset - origin.x, at.y + g1->yOffset - origin.y });
    };
    for (auto* head = session->PaintHead; head != nullptr; head = head->NextQuadrantEntry)
        for (auto* ps = head; ps != nullptr; ps = ps->Children)
        {
            add(*ps, ps->image_id, ps->ScreenPos);
            for (auto* extra = ps->Attached; extra != nullptr; extra = extra->NextEntry)
                if (!extra->IsMasked)
                    add(*ps, extra->image_id, ps->ScreenPos + extra->RelativePos);
        }
    PaintSessionFree(session);
    return out;
}

namespace
{
    struct Vec
    {
        float x = 0, y = 0, z = 0;
        Vec operator+(Vec o) const { return { x + o.x, y + o.y, z + o.z }; }
        Vec operator-(Vec o) const { return { x - o.x, y - o.y, z - o.z }; }
        Vec operator*(float k) const { return { x * k, y * k, z * k }; }
        float dot(Vec o) const { return x * o.x + y * o.y + z * o.z; }
        Vec cross(Vec o) const { return { y * o.z - z * o.y, z * o.x - x * o.z, x * o.y - y * o.x }; }
        float length() const { return std::sqrt(dot(*this)); }
        Vec unit() const { float l = length(); return l > 1e-6f ? *this * (1 / l) : Vec{ 0, 0, 1 }; }
    };
    const Vec kToCamera = Vec{ std::cos(float(M_PI) / 6), std::cos(float(M_PI) / 6), std::sin(float(M_PI) / 6) * float(M_SQRT2) }.unit();

    // Which colours a part has: it is only covered with pixels of these.
    struct Colours
    {
        int low = 1, high = 255;
        bool has(uint8_t p) const { return p >= low && p <= high; }
    };

    // Side counts from the middle, up from the base of flat track, in the game's height units.
    struct Strip
    {
        Colours colours;
        float side1, up1, side2, up2; // with the train's right in the direction from 1 to 2, it is seen from above
        bool sheet = false;           // cut out like its pixels, and seen from both sides
    };
    struct Tie
    {
        Strip strip;
        float gap, width;
    };
    struct Post // upright, in the piece's own space
    {
        Colours colours;
        Vec low, high;
    };
    struct Section
    {
        std::vector<int> tracks; // the pieces that have it. Empty: all others.
        std::vector<Strip> strips;
        std::vector<Tie> ties;
        std::vector<Post> posts;
        Lean lean;
    };

    struct Frame
    {
        Vec at, way, side, up;
        float trains; // how high they run above the base of flat track
        Vec point(float s, float u) const { return at + side * s + up * ((u - trains) * kTrueHeight); }
    };

    struct Cell
    {
        Vec corners[4]; // anticlockwise from the side where it is seen, in true lengths
        Colours colours;
        bool sheet;
        int run, step; // neighbours of a run follow each other
    };

    const std::pair<TrackStyle, const char*> kStyles[] = {
        { TrackStyle::loopingRollerCoaster, "looping" },
        { TrackStyle::juniorRollerCoaster, "junior" },
        { TrackStyle::classicWoodenRollerCoaster, "classic_wooden" },
        { TrackStyle::miniRollerCoaster, "mini" },
        { TrackStyle::woodenWildMouse, "wooden_wild_mouse" },
        { TrackStyle::mineTrainCoaster, "mine_train" },
        { TrackStyle::carRide, "car_ride" },
        { TrackStyle::miniatureRailway, "miniature_railway" },
        { TrackStyle::logFlume, "log_flume" },
        { TrackStyle::dinghySlide, "dinghy_slide" },
        { TrackStyle::steeplechase, "steeplechase" },
        { TrackStyle::monorail, "monorail" },
        { TrackStyle::suspendedSwingingCoaster, "suspended_swinging" },
        { TrackStyle::classicStandUpRollerCoaster, "classic_stand_up" },
        { TrackStyle::corkscrewRollerCoaster, "corkscrew" },
        { TrackStyle::goKarts, "go_karts" },
        { TrackStyle::boatHire, "boat_hire" },
        { TrackStyle::chairlift, "chairlift" },
        { TrackStyle::miniSuspendedCoaster, "mini_suspended" },
        { TrackStyle::bobsleighCoaster, "bobsleigh" },
        { TrackStyle::invertedRollerCoaster, "inverted" },
        { TrackStyle::compactInvertedCoaster, "compact_inverted" },
        { TrackStyle::reverseFreefallCoaster, "reverse_freefall" },
        { TrackStyle::riverRapids, "river_rapids" },
        { TrackStyle::twisterRollerCoaster, "twister" },
    };

    Colours readColours(const std::string& word)
    {
        if (word == "main")
            return { 243, 254 };
        if (word == "second")
            return { 202, 213 };
        Colours out;
        sscanf(word.c_str(), "%d-%d", &out.low, &out.high);
        return out;
    }

    std::vector<Section> readSections(const std::string& path)
    {
        std::vector<Section> out(1);
        std::ifstream file(path);
        if (!file)
            return {};
        std::string line, kind, colour;
        while (std::getline(file, line))
        {
            std::istringstream words(line);
            if (!(words >> kind) || kind[0] == '#')
                continue;
            if (kind == "track")
            {
                Lean lean = out.front().lean;
                out.emplace_back().lean = lean;
                for (int n; words >> n;)
                    out.back().tracks.push_back(n);
                continue;
            }
            if (kind == "lean")
            {
                auto& lean = out.back().lean;
                words >> lean.small >> lean.large;
                if (float centre; words >> centre)
                    lean.centre = centre;
                continue;
            }
            words >> colour;
            float n[8] = {};
            int count = 0;
            while (count < 8 && words >> n[count])
                count++;
            auto& section = out.back();
            Colours colours = readColours(colour);
            std::vector<Strip> strips;
            float inner = 0;
            if (kind == "tube" || kind == "arc") // side up radius corners, or side up radius from to corners
            {
                bool isTube = kind == "tube";
                int corners = int(isTube ? n[3] : n[5]);
                float from = isTube ? 90 + 180 / n[3] : n[3], step = isTube ? -360 / n[3] : (n[4] - n[3]) / n[5];
                auto side = [&](int k) { return n[0] + n[2] * std::cos((from + step * k) * float(M_PI) / 180); };
                auto up = [&](int k) { return n[1] + n[2] / kTrueHeight * std::sin((from + step * k) * float(M_PI) / 180); };
                for (int k = 0; k < corners; k++)
                    strips.push_back({ colours, side(k), up(k), side(k + 1), up(k + 1) });
                inner = n[0] - (isTube ? n[2] : 1000);
            }
            else if (kind == "box") // low side, low up, high side, high up
            {
                strips = { { colours, n[0], n[3], n[2], n[3] }, { colours, n[2], n[3], n[2], n[1] },
                           { colours, n[2], n[1], n[0], n[1] }, { colours, n[0], n[1], n[0], n[3] } };
                inner = n[0];
            }
            else if (kind == "strip" || kind == "sheet")
            {
                strips = { { colours, n[0], n[1], n[2], n[3], kind == "sheet" } };
                inner = std::min(n[0], n[2]);
            }
            else if (kind == "tie") // gap width, side up side up
            {
                strips = { { colours, n[2], n[3], n[4], n[5] } };
                inner = std::min(n[2], n[4]);
            }
            else if (kind == "post")
            {
                section.posts.push_back({ colours, { n[0], n[1], n[2] }, { n[3], n[4], n[5] } });
                continue;
            }
            if (inner >= 0)
                for (size_t i = 0, end = strips.size(); i < end; i++)
                {
                    auto s = strips[i];
                    strips.push_back({ s.colours, -s.side2, s.up2, -s.side1, s.up1, s.sheet });
                }
            for (auto& s : strips)
                if (kind == "tie")
                    section.ties.push_back({ s, n[0], n[1] });
                else
                    section.strips.push_back(s);
        }
        return out;
    }

    // Degrees upwards, or nothing in a corkscrew, where the game stores no angle.
    std::optional<float> steepness(VehiclePitch pitch)
    {
        static const float kFirst[] = { 0, 12.5f, 25, 42, 60, -12.5f, -25, -42, -60, 75, 90, 105, 120, 135, 150, 165, 180, -75, -90, -105, -120, -135, -150, -165 };
        if (size_t(pitch) < std::size(kFirst))
            return kFirst[size_t(pitch)];
        if (pitch < VehiclePitch::upHalfHelixLarge)
            return std::nullopt;
        switch (pitch)
        {
            case VehiclePitch::up8: return 8;
            case VehiclePitch::up16: return 16;
            case VehiclePitch::up50: return 50;
            case VehiclePitch::down8: return -8;
            case VehiclePitch::down16: return -16;
            case VehiclePitch::down50: return -50;
            case VehiclePitch::uninvertingDown25: return -25;
            case VehiclePitch::uninvertingDown42: return -42;
            case VehiclePitch::uninvertingDown60: return -60;
            default: return 0;
        }
    }

    void smooth(std::vector<Vec>& v, float sigma)
    {
        auto from = v;
        int reach = int(sigma * 4 + .5f), last = int(v.size()) - 1;
        for (int i = 0; i <= last; i++)
        {
            Vec sum;
            float total = 0;
            for (int k = -reach; k <= reach; k++)
            {
                float w = std::exp(-.5f * k * k / (sigma * sigma));
                sum = sum + from[size_t(std::clamp(i + k, 0, last))] * w, total += w;
            }
            v[size_t(i)] = sum * (1 / total);
        }
    }

    // The way that a train goes over a piece, from the middle of its first tile.
    std::vector<Frame> pathOf(TrackElemType type, float height, const Lean& lean)
    {
        constexpr int kPad = 12;
        int size = VehicleGetMoveInfoSize(VehicleTrackSubposition::standard, type, 0);
        if (size < 6)
            return {};
        auto* info = gTrackVehicleInfo[0][size_t(type) << 2]->info;
        float base = TrackMetadata::GetTrackElementDescriptor(type).sequenceData.sequences[0].clearance.z;
        std::vector<Vec> at, up;
        std::vector<bool> known;
        Vec first, last;
        for (int i = 0; i < size; i++)
        {
            float yaw = info[i].yaw * float(M_PI) / 16;
            auto steep = steepness(info[i].pitch);
            float pitch = steep.value_or(0) * float(M_PI) / 180, roll = lean.left(info[i].roll) * float(M_PI) / 180;
            Vec ahead{ -std::cos(yaw), std::sin(yaw), 0 }, side{ std::sin(yaw), std::cos(yaw), 0 }, high{ 0, 0, 1 };
            Vec top = high * std::cos(pitch) - ahead * std::sin(pitch);
            up.push_back(top * std::cos(roll) - side * std::sin(roll));
            at.push_back({ info[i].x - 16.f, info[i].y - 16.f, (info[i].z + base + height) * kTrueHeight });
            if (lean.centre)
                at.back() = at.back() + (top - up.back()) * ((*lean.centre - height) * kTrueHeight);
            known.push_back(steep.has_value());
            last = ahead * std::cos(pitch) + high * std::sin(pitch);
            if (i == 0)
                first = last;
        }
        auto isHelix = [](VehiclePitch p) { return p >= VehiclePitch::upHalfHelixLarge && p <= VehiclePitch::downQuarterHelix; };
        if (isHelix(info[0].pitch))
            first = (at[4] - at[0]).unit();
        if (isHelix(info[size - 1].pitch))
            last = (at[size_t(size) - 1] - at[size_t(size) - 5]).unit();
        Vec start = at.front(), end = at.back();
        for (int i = 1; i <= kPad; i++)
        {
            at.insert(at.begin(), start - first * float(i)), at.push_back(end + last * float(i));
            up.insert(up.begin(), up.front()), up.push_back(up.back());
            known.insert(known.begin(), true), known.push_back(true);
        }
        smooth(at, 3);
        size_t count = at.size();
        std::vector<Vec> way(count);
        for (size_t i = 0; i < count; i++)
            way[i] = (at[std::min(i + 1, count - 1)] - at[i == 0 ? 0 : i - 1]).unit();
        auto square = [&] {
            for (size_t i = 0; i < count; i++)
                up[i] = (up[i] - way[i] * up[i].dot(way[i])).unit();
        };
        square();
        for (size_t i = 1; i < count; i++)
        {
            if (known[i])
                continue;
            size_t a = i - 1, b = i;
            while (!known[b])
                b++;
            Vec wanted = up[b];
            for (size_t k = i; k <= b; k++)
                up[k] = (up[k - 1] - way[k] * up[k - 1].dot(way[k])).unit();
            float left = std::atan2(up[b].cross(wanted).dot(way[b]), up[b].dot(wanted));
            for (size_t k = i; k <= b; k++)
            {
                float t = left * float(k - a) / float(b - a);
                up[k] = up[k] * std::cos(t) + way[k].cross(up[k]) * std::sin(t);
            }
            i = b;
        }
        smooth(up, 5);
        square();
        std::vector<Frame> out;
        for (size_t i = kPad - 1; i <= count - kPad; i++)
            out.push_back({ at[i], way[i], way[i].cross(up[i]), up[i], height });
        return out;
    }

    void addPost(std::vector<Cell>& cells, const Post& post, int& run)
    {
        Vec a = post.low, b = post.high;
        a.z *= kTrueHeight, b.z *= kTrueHeight;
        auto add = [&](Vec p, Vec q, Vec r, Vec s) { cells.push_back({ { p, q, r, s }, post.colours, false, run++, 0 }); };
        add({ b.x, a.y, a.z }, { b.x, b.y, a.z }, { b.x, b.y, b.z }, { b.x, a.y, b.z });
        add({ a.x, b.y, a.z }, { a.x, a.y, a.z }, { a.x, a.y, b.z }, { a.x, b.y, b.z });
        add({ b.x, b.y, a.z }, { a.x, b.y, a.z }, { a.x, b.y, b.z }, { b.x, b.y, b.z });
        add({ a.x, a.y, a.z }, { b.x, a.y, a.z }, { b.x, a.y, b.z }, { a.x, a.y, b.z });
        add({ a.x, a.y, b.z }, { b.x, a.y, b.z }, { b.x, b.y, b.z }, { a.x, b.y, b.z });
    }

    std::vector<Cell> sweep(const std::vector<Frame>& path, const Section& section)
    {
        constexpr float kLongest = 16, kLeastTurn = .976f; // cosine of 12.5 degrees
        std::vector<Cell> cells;
        int run = 0;
        std::vector<size_t> stops{ 0 };
        std::vector<float> far{ 0 };
        for (size_t i = 1; i < path.size(); i++)
            far.push_back(far.back() + (path[i].at - path[i - 1].at).length());
        for (size_t i = 1; i < path.size(); i++)
        {
            auto &from = path[stops.back()], &to = path[i];
            if (i + 1 == path.size() || far[i] - far[stops.back()] > kLongest || from.way.dot(to.way) < kLeastTurn || from.up.dot(to.up) < kLeastTurn)
                stops.push_back(i);
        }
        if (stops.size() > 2 && far[stops.back()] - far[stops[stops.size() - 2]] < 3)
            stops.erase(stops.end() - 2);
        for (auto& s : section.strips)
        {
            for (size_t k = 0; k + 1 < stops.size(); k++)
            {
                auto &a = path[stops[k]], &b = path[stops[k + 1]];
                Vec p = a.point(s.side1, s.up1), q = a.point(s.side2, s.up2), r = b.point(s.side2, s.up2), t = b.point(s.side1, s.up1);
                cells.push_back({ { p, q, r, t }, s.colours, s.sheet, run, int(k) });
            }
            run++;
        }
        for (auto& tie : section.ties)
        {
            int count = std::max(int(std::lround(far.back() / tie.gap)), 1);
            for (int k = 0; k < count; k++)
            {
                float middle = (k + .5f) * far.back() / count;
                auto at = [&](float d) {
                    size_t i = size_t(std::lower_bound(far.begin(), far.end(), d) - far.begin());
                    return path[std::min(i, path.size() - 1)];
                };
                Frame f = at(middle);
                Vec half = f.way * (tie.width / 2);
                auto& s = tie.strip;
                Vec p = f.point(s.side1, s.up1), q = f.point(s.side2, s.up2);
                cells.push_back({ { p - half, q - half, q + half, p + half }, s.colours, false, run, k });
                cells.push_back({ { p + half, q + half, q - half, p - half }, s.colours, false, run + 1, k });
            }
            run += 2;
        }
        for (auto& post : section.posts)
            addPost(cells, post, run);
        return cells;
    }

    struct Spot
    {
        float x, y, depth;
    };
    Spot onScreen(Vec v, int view)
    {
        for (int i = 0; i < view; i++)
            v = { v.y, -v.x, v.z };
        return { v.y - v.x, (v.x + v.y) / 2 - v.z / kTrueHeight, v.dot(kToCamera) };
    }

    // One view of a whole piece: the game's pixels and the depth of the shape in front of the camera.
    struct Look
    {
        int left = 0, top = 0, width = 0, height = 0;
        std::vector<PieceSprite> sprites;
        std::vector<SpritePixels> pixels;
        std::vector<bool> ours; // the sprites that the shape stands for
        std::vector<uint8_t> colour;
        std::vector<int16_t> owner;
        std::vector<float> depth;

        int index(float x, float y) const
        {
            int i = int(std::floor(x)) - left, j = int(std::floor(y)) - top;
            return i < 0 || j < 0 || i >= width || j >= height ? -1 : j * width + i;
        }
    };

    void fillDepth(Look& look, const Spot* s)
    {
        for (int part = 0; part < 2; part++)
        {
            Spot a = s[0], b = s[part + 1], c = s[part + 2];
            float area = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
            if (std::abs(area) < 1e-3f)
                continue;
            int x0 = int(std::floor(std::min({ a.x, b.x, c.x }))), x1 = int(std::floor(std::max({ a.x, b.x, c.x })));
            int y0 = int(std::floor(std::min({ a.y, b.y, c.y }))), y1 = int(std::floor(std::max({ a.y, b.y, c.y })));
            for (int y = y0; y <= y1; y++)
                for (int x = x0; x <= x1; x++)
                {
                    float px = x + .5f, py = y + .5f;
                    float v = ((px - a.x) * (c.y - a.y) - (py - a.y) * (c.x - a.x)) / area;
                    float w = ((b.x - a.x) * (py - a.y) - (b.y - a.y) * (px - a.x)) / area;
                    int i = look.index(px, py);
                    if (i < 0 || v < 0 || w < 0 || v + w > 1)
                        continue;
                    look.depth[size_t(i)] = std::max(look.depth[size_t(i)], a.depth + v * (b.depth - a.depth) + w * (c.depth - a.depth));
                }
        }
    }

    Look lookAt(const Ride& ride, const TrackElement& track, const std::vector<Cell>& cells, int view)
    {
        constexpr float kEmpty = -1e9f, kLeastCovered = .5f;
        Look out;
        out.sprites = paintPiece(ride, track, 0, view);
        std::erase_if(out.sprites, [](auto& s) { return isSupport(s.image.GetIndex()); });
        int right = -(1 << 20), bottom = right;
        out.left = out.top = 1 << 20;
        for (auto& s : out.sprites)
        {
            out.pixels.push_back(spritePixels(s.image.GetIndex()));
            out.left = std::min(out.left, s.x - 4), out.top = std::min(out.top, s.y - 4);
            right = std::max(right, s.x + out.pixels.back().width + 4), bottom = std::max(bottom, s.y + out.pixels.back().height + 4);
        }
        out.width = std::max(right - out.left, 0), out.height = std::max(bottom - out.top, 0);
        size_t size = size_t(out.width) * size_t(out.height);
        out.colour.assign(size, 0), out.owner.assign(size, -1), out.depth.assign(size, kEmpty);
        for (auto& cell : cells)
        {
            Spot s[4];
            for (int i = 0; i < 4; i++)
                s[i] = onScreen(cell.corners[i], view);
            fillDepth(out, s);
        }
        auto isNear = [&](int x, int y) {
            for (int dy = -2; dy <= 2; dy++)
                for (int dx = -2; dx <= 2; dx++)
                    if (int i = out.index(x + dx + .5f, y + dy + .5f); i >= 0 && out.depth[size_t(i)] > kEmpty)
                        return true;
            return false;
        };
        for (size_t n = 0; n < out.sprites.size(); n++)
        {
            auto &s = out.sprites[n];
            auto &p = out.pixels[n];
            int filled = 0, covered = 0;
            for (int y = 0; y < p.height; y++)
                for (int x = 0; x < p.width; x++)
                    if (p.indices[size_t(y) * p.width + x])
                        filled++, covered += isNear(s.x + x, s.y + y);
            out.ours.push_back(covered >= filled * kLeastCovered);
            if (!out.ours.back())
                continue;
            for (int y = 0; y < p.height; y++)
                for (int x = 0; x < p.width; x++)
                    if (uint8_t c = p.indices[size_t(y) * p.width + x])
                    {
                        size_t i = size_t(out.index(s.x + x + .5f, s.y + y + .5f));
                        out.colour[i] = c, out.owner[i] = int16_t(n);
                    }
        }
        return out;
    }

    // How well one view shows a cell, and where its pixels are.
    struct Fit
    {
        float score = 0;
        int sprite = -1, shiftX = 0, shiftY = 0;
    };

    constexpr int kAlong = 5, kAcross = 3;
    void samples(const Spot* s, Spot* out)
    {
        for (int j = 0; j < kAlong; j++)
            for (int i = 0; i < kAcross; i++)
            {
                float v = (j + .5f) / kAlong, u = (i + .5f) / kAcross;
                float w[4] = { (1 - u) * (1 - v), u * (1 - v), u * v, (1 - u) * v };
                Spot p{ 0, 0, 0 };
                for (int k = 0; k < 4; k++)
                    p.x += s[k].x * w[k], p.y += s[k].y * w[k], p.depth += s[k].depth * w[k];
                *out++ = p;
            }
    }

    Fit fitTo(const Look& look, const Cell& cell, int view)
    {
        constexpr int kCount = kAlong * kAcross, kReach = 2;
        constexpr float kBehind = 1.5f, kPerPixel = .06f;
        Vec normal = (cell.corners[1] - cell.corners[0]).cross(cell.corners[3] - cell.corners[0]).unit();
        for (int i = 0; i < view; i++)
            normal = { normal.y, -normal.x, normal.z };
        float facing = normal.dot(kToCamera);
        if (cell.sheet)
            facing = std::abs(facing);
        Fit out;
        if (facing < .08f)
            return out;
        Spot corners[4], spots[kCount];
        for (int i = 0; i < 4; i++)
            corners[i] = onScreen(cell.corners[i], view);
        samples(corners, spots);
        int seen = 0;
        for (auto& s : spots)
            if (int i = look.index(s.x, s.y); i >= 0)
                seen += look.depth[size_t(i)] <= s.depth + kBehind;
        if (seen == 0)
            return out;
        float best = 0;
        for (int dy = -kReach; dy <= kReach; dy++)
            for (int dx = -kReach; dx <= kReach; dx++)
            {
                int right = 0;
                std::map<int, int> owners;
                for (auto& s : spots)
                    if (int i = look.index(s.x + dx, s.y + dy); i >= 0 && look.owner[size_t(i)] >= 0)
                    {
                        if (cell.colours.has(look.colour[size_t(i)]))
                            right++, owners[look.owner[size_t(i)]]++;
                        else if (cell.sheet)
                            right--;
                    }
                float match = float(right) / kCount - kPerPixel * float(std::hypot(dx, dy));
                if (match <= best)
                    continue;
                best = match;
                out.shiftX = dx, out.shiftY = dy;
                out.sprite = std::max_element(owners.begin(), owners.end(), [](auto& a, auto& b) { return a.second < b.second; })->first;
            }
        out.score = out.sprite < 0 ? 0 : best * facing * float(seen) / kCount;
        return out;
    }

    // The part of a polygon that has a place on a sprite.
    std::vector<Corner> within(std::vector<Corner> corners, int width, int height)
    {
        auto cut = [&](auto inside) {
            std::vector<Corner> out;
            for (size_t i = 0; i < corners.size(); i++)
            {
                auto &a = corners[i], &b = corners[(i + 1) % corners.size()];
                float p = inside(a), q = inside(b);
                if (p >= 0)
                    out.push_back(a);
                if ((p > 0 && q < 0) || (p < 0 && q > 0))
                {
                    float t = p / (p - q);
                    Corner c = a;
                    c.x += (b.x - a.x) * t, c.y += (b.y - a.y) * t, c.z += (b.z - a.z) * t, c.u += (b.u - a.u) * t, c.v += (b.v - a.v) * t;
                    out.push_back(c);
                }
            }
            corners = std::move(out);
        };
        cut([](const Corner& c) { return c.u; });
        cut([](const Corner& c) { return c.v; });
        cut([&](const Corner& c) { return width - c.u; });
        cut([&](const Corner& c) { return height - c.v; });
        return corners;
    }

    using Sprites = std::unordered_map<uint64_t, std::vector<TrackFace>>;
    uint64_t spriteKey(uint32_t image, int sequence, int view)
    {
        return uint64_t(image) << 16 | uint64_t(sequence) << 2 | uint64_t(view);
    }

    // Lays pixels over a solid face. Where it crosses from one sprite to the next, it is cut into smaller faces.
    void addSolid(Sprites& out, const Look& look, int view, std::array<Corner, 4> c, size_t best)
    {
        constexpr int kGrid = 5;
        constexpr float kSmallest = 2.5f;
        std::vector<int> found(look.sprites.size());
        int any = 0;
        for (int j = 0; j < kGrid; j++)
            for (int i = 0; i < kGrid; i++)
            {
                float a = (i + .5f) / kGrid, b = (j + .5f) / kGrid;
                float w[4] = { (1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b }, u = 0, v = 0;
                for (int k = 0; k < 4; k++)
                    u += c[size_t(k)].u * w[k], v += c[size_t(k)].v * w[k];
                bool isAny = false;
                for (size_t n = 0; n < look.sprites.size(); n++)
                {
                    auto& p = look.pixels[n];
                    int x = int(std::floor(u)) - look.sprites[n].x, y = int(std::floor(v)) - look.sprites[n].y;
                    if (!look.ours[n] || x < 0 || y < 0 || x >= p.width || y >= p.height || !p.indices[size_t(y) * p.width + x])
                        continue;
                    found[n]++, isAny = true;
                }
                any += isAny;
            }
        if (any > 0)
            best = size_t(std::max_element(found.begin(), found.end()) - found.begin());
        auto apart = [](const Corner& p, const Corner& q) { return std::hypot(p.u - q.u, p.v - q.v); };
        float across = std::max(apart(c[0], c[1]), apart(c[3], c[2])), along = std::max(apart(c[1], c[2]), apart(c[0], c[3]));
        if (found[best] < any && std::max(across, along) > kSmallest)
        {
            auto middle = [](Corner p, const Corner& q) {
                p.x = (p.x + q.x) / 2, p.y = (p.y + q.y) / 2, p.z = (p.z + q.z) / 2, p.u = (p.u + q.u) / 2, p.v = (p.v + q.v) / 2;
                return p;
            };
            if (across > along)
            {
                Corner low = middle(c[0], c[1]), high = middle(c[3], c[2]);
                addSolid(out, look, view, { c[0], low, high, c[3] }, best);
                addSolid(out, look, view, { low, c[1], c[2], high }, best);
            }
            else
            {
                Corner left = middle(c[0], c[3]), right = middle(c[1], c[2]);
                addSolid(out, look, view, { c[0], c[1], right, left }, best);
                addSolid(out, look, view, { left, right, c[2], c[3] }, best);
            }
            return;
        }
        auto& sprite = look.sprites[best];
        for (auto& p : c)
        {
            p.u = std::clamp(p.u - sprite.x, .2f, look.pixels[best].width - .2f);
            p.v = std::clamp(p.v - sprite.y, .2f, look.pixels[best].height - .2f);
        }
        out[spriteKey(sprite.image.GetIndex(), sprite.sequence, view)].push_back({ Surface::solid, { c.begin(), c.end() } });
    }

    Sprites makePiece(const Ride& ride, const TrackElement& track, const Section& section, float height)
    {
        constexpr float kLeastScore = .06f, kSwitch = .12f;
        Sprites out;
        auto cells = sweep(pathOf(uncoverTrackType(track.getTrackType()), height, section.lean), section);
        if (cells.empty())
            return out;
        Look looks[4];
        std::vector<std::array<Fit, 4>> fits(cells.size());
        for (int view = 0; view < 4; view++)
        {
            looks[view] = lookAt(ride, track, cells, view);
            for (size_t i = 0; i < cells.size(); i++)
                fits[i][size_t(view)] = fitTo(looks[view], cells[i], view);
            for (size_t n = 0; n < looks[view].sprites.size(); n++)
                if (looks[view].ours[n])
                    out[spriteKey(looks[view].sprites[n].image.GetIndex(), looks[view].sprites[n].sequence, view)];
        }

        // Neighbours of a run keep the same view where they can, because each view is lit from another side.
        std::map<int, std::vector<size_t>> runs;
        for (size_t i = 0; i < cells.size(); i++)
            runs[cells[i].run].push_back(i);
        std::vector<int> chosen(cells.size());
        for (auto& [run, members] : runs)
        {
            std::vector<std::array<int, 4>> from(members.size());
            std::array<float, 4> total{};
            for (size_t k = 0; k < members.size(); k++)
            {
                auto before = total;
                for (int v = 0; v < 4; v++)
                {
                    int best = v;
                    for (int w = 0; w < 4; w++)
                        if (before[size_t(w)] - (w == v ? 0 : kSwitch) > before[size_t(best)] - (best == v ? 0 : kSwitch))
                            best = w;
                    from[k][size_t(v)] = best;
                    total[size_t(v)] = before[size_t(best)] - (best == v ? 0 : kSwitch) + fits[members[k]][size_t(v)].score;
                }
            }
            int v = int(std::max_element(total.begin(), total.end()) - total.begin());
            for (size_t k = members.size(); k-- > 0;)
            {
                chosen[members[k]] = v;
                v = from[k][size_t(v)];
            }
        }
        auto scoreOf = [&](size_t i) { return fits[i][size_t(chosen[i])].score; };
        for (size_t i = 0; i < cells.size(); i++)
        {
            auto best = std::max_element(fits[i].begin(), fits[i].end(), [](auto& a, auto& b) { return a.score < b.score; });
            if (scoreOf(i) < kLeastScore)
                chosen[i] = int(best - fits[i].begin());
        }
        for (size_t i = 0; i < cells.size(); i++)
        {
            size_t source = i;
            if (scoreOf(i) < kLeastScore)
            {
                float best = -1e9f;
                for (size_t k = 0; k < cells.size(); k++)
                {
                    if (scoreOf(k) < kLeastScore || cells[k].colours.low != cells[i].colours.low)
                        continue;
                    float far = (cells[k].corners[0] + cells[k].corners[2] - cells[i].corners[0] - cells[i].corners[2]).length();
                    if (scoreOf(k) - far * .1f > best)
                        best = scoreOf(k) - far * .1f, source = k;
                }
                if (source == i)
                    continue;
            }
            int view = chosen[source];
            auto& fit = fits[source][size_t(view)];
            auto& look = looks[view];
            std::vector<Corner> corners;
            for (int k = 0; k < 4; k++)
            {
                Spot s = onScreen(cells[source].corners[k], view);
                Vec at = cells[i].corners[k];
                corners.push_back({ at.x, at.y, at.z / kTrueHeight, s.x + fit.shiftX, s.y + fit.shiftY });
            }
            if (!cells[i].sheet)
            {
                addSolid(out, look, view, { corners[0], corners[1], corners[2], corners[3] }, size_t(fit.sprite));
                continue;
            }
            for (size_t n = 0; n < look.sprites.size(); n++)
            {
                auto& sprite = look.sprites[n];
                if (!look.ours[n])
                    continue;
                auto part = corners;
                for (auto& c : part)
                    c.u -= sprite.x, c.v -= sprite.y;
                part = within(part, look.pixels[n].width, look.pixels[n].height);
                if (part.size() < 3)
                    continue;
                auto& faces = out[spriteKey(sprite.image.GetIndex(), sprite.sequence, view)];
                faces.push_back({ Surface::cutOut, part });
                std::reverse(part.begin(), part.end());
                faces.push_back({ Surface::cutOut, std::move(part) });
            }
        }
        return out;
    }

    std::map<TrackStyle, std::vector<Section>> gSections;
    std::unordered_map<uint64_t, Sprites> gPieces;
}

void forgetTracks()
{
    gSections.clear();
    gPieces.clear();
}

const std::vector<TrackFace>* trackFaces(const Ride& ride, const TrackElement& track, uint32_t image, int view)
{
    auto type = track.getTrackType();
    auto& rtd = GetRideTypeDescriptor(track.getRideType());
    bool inverted = track.isInverted() && rtd.flags.has(RtdFlag::hasInvertedVariant);
    auto style = getTrackDrawerEntry(rtd, inverted, trackTypeIsCovered(type)).trackStyle;
    auto name = std::find_if(std::begin(kStyles), std::end(kStyles), [&](auto& s) { return s.first == style; });
    if (name == std::end(kStyles))
        return nullptr;
    auto [sections, isNewStyle] = gSections.try_emplace(style);
    if (isNewStyle)
        sections->second = readSections(gHome + "/shapes/track/" + name->second + ".txt");
    if (sections->second.empty())
        return nullptr;
    uint64_t key = uint64_t(type) << 24 | uint64_t(track.getRideType()) << 8 | uint64_t(inverted) << 2 | uint64_t(track.hasChain()) << 1
        | uint64_t(track.isBrakeClosed());
    auto [piece, isNew] = gPieces.try_emplace(key);
    if (isNew)
    {
        auto* section = &sections->second[0];
        for (auto& s : sections->second)
            if (std::find(s.tracks.begin(), s.tracks.end(), int(uncoverTrackType(type))) != s.tracks.end())
                section = &s;
        piece->second = makePiece(ride, track, *section, rtd.Heights.VehicleZOffset);
    }
    auto found = piece->second.find(spriteKey(image, track.getSequenceIndex(), view));
    return found == piece->second.end() ? nullptr : &found->second;
}
