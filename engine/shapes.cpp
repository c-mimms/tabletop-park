#include "shapes.h"

#include "platform.h"

#include <fstream>
#include <openrct2/Context.h>
#include <openrct2/interface/Viewport.h>
#include <openrct2/object/LargeSceneryEntry.h>
#include <openrct2/object/Object.h>
#include <openrct2/object/ObjectManager.h>
#include <openrct2/object/StationObject.h>
#include <openrct2/SpriteIds.h>
#include <openrct2/ride/Ride.h>
#include <openrct2/ride/RideData.h>
#include <openrct2/ride/TrackData.h>
#include <openrct2/ride/Vehicle.h>
#include <openrct2/ride/ted/TrackElementDescriptor.h>
#include <openrct2/world/Map.h>
#include <openrct2/world/tile_element/EntranceElement.h>
#include <openrct2/world/tile_element/LargeSceneryElement.h>
#include <openrct2/world/tile_element/SmallSceneryElement.h>
#include <openrct2/world/tile_element/TileElement.h>
#include <openrct2/world/tile_element/TrackElement.h>
#include <sstream>

using namespace OpenRCT2;

constexpr uint32_t kCoverPictures = 12;
constexpr uint32_t kMazeFirst = 21938, kMazeEnd = 21938 + 4 * 13;
constexpr int kMazeMiddles[] = { 1, 8, 16, 24, 31 };

bool isTower(const Ride& ride)
{
    return ride.getRideTypeDescriptor().StartTrackPiece == TrackElemType::towerBase;
}

// The game's own note of where a ride stands is its last tile if a player built it.
CoordsXY firstTile(const TrackElement& track, CoordsXY tile)
{
    auto& start = TrackMetadata::GetTrackElementDescriptor(track.getTrackType()).sequenceData.sequences[track.getSequenceIndex()].clearance;
    return tile - CoordsXY{ start.x, start.y }.rotate(track.getDirection());
}

int coverPicture(const StationObject& style, uint32_t image)
{
    for (uint32_t first : { style.shelterIndex, style.shelterGlassIndex })
        if (first != kImageIndexUndefined && image >= first && image < first + kCoverPictures)
            return int(image - first);
    return -1;
}

Stance stanceOf(const PaintStruct& ps, int rotation)
{
    Stance out;
    auto& objects = GetContext()->GetObjectManager();
    if (ps.InteractionItem == ViewportInteractionItem::entity)
    {
        auto* car = ps.Entity != nullptr && ps.Entity->type == EntityType::vehicle ? static_cast<const Vehicle*>(ps.Entity) : nullptr;
        auto* ride = car == nullptr ? nullptr : car->GetRide();
        if (ride == nullptr)
            return out;
        if (isTower(*ride))
        {
            out.object = objects.GetLoadedObject(ObjectType::ride, ride->subtype);
            out.x = car->x, out.y = car->y, out.z = car->z;
            out.direction = car->orientation / 8;
            out.turns = true;
            return out;
        }
        // A flat ride's tiles draw its cars.
    }
    if (ps.Element == nullptr)
        return out;
    CoordsXY tile = ps.MapPos;
    out.z = ps.Element->getBaseZ();
    out.direction = ps.Element->getDirection();
    if (auto* track = ps.Element->asTrack())
    {
        auto* ride = GetRide(track->getRideIndex());
        if (ride != nullptr && isTower(*ride))
        {
            // Each length of the mast is an object of its own, so that a tower can have any height.
            out.object = objects.GetLoadedObject(ObjectType::ride, ride->subtype);
            out.sequence = track->getSequenceIndex();
            out.z += (ps.Bounds.z - out.z) / 32 * 32;
            out.x = tile.x + 16, out.y = tile.y + 16;
            return out;
        }
        uint32_t image = ps.image_id.GetIndex();
        if (ride != nullptr && ride->type == RIDE_TYPE_MAZE && image >= kMazeFirst && image < kMazeEnd)
        {
            // Each wall and post is an object of its own, because each looks different from every side.
            auto middle = [](int low, int high, int start) {
                int at = (low + high) / 2 - start;
                int best = kMazeMiddles[0];
                for (int m : kMazeMiddles)
                    if (std::abs(m - at) < std::abs(best - at))
                        best = m;
                return start + best;
            };
            out.object = objects.GetLoadedObject(ObjectType::ride, ride->subtype);
            out.direction = 0;
            out.x = middle(ps.Bounds.x, ps.Bounds.x_end, tile.x), out.y = middle(ps.Bounds.y, ps.Bounds.y_end, tile.y);
            return out;
        }
        if (auto* style = ride == nullptr ? nullptr : ride->getStationObject(); style != nullptr && coverPicture(*style, image) >= 0)
        {
            // Each tile of a platform roof is an object of its own. The picture tells its height, which is not always the track's.
            int x = tile.x + 16, y = tile.y + 16;
            int down[4] = { x + y, y - x, -x - y, x - y };
            out.object = style;
            out.sequence = kCoverSequence + coverPicture(*style, image) / 6;
            out.direction = out.direction & 1;
            out.x = x, out.y = y, out.z = down[rotation] / 2 - 16 - ps.ScreenPos.y;
            return out;
        }
        if (ride == nullptr
            || !ride->getRideTypeDescriptor().flags.hasAny(RtdFlag::isFlatRide, RtdFlag::isShopOrFacility))
            return out;
        out.object = objects.GetLoadedObject(ObjectType::ride, ride->subtype);
        if (ride->type == RIDE_TYPE_SPACE_RINGS)
        {
            // Four equal units, each on a corner of the middle tile.
            auto corner = [](int low, int high) { return ((low + high) / 2 + 16) / 32 * 32; };
            out.x = corner(ps.Bounds.x, ps.Bounds.x_end), out.y = corner(ps.Bounds.y, ps.Bounds.y_end);
            return out;
        }
        out.sequence = track->getSequenceIndex();
        if (ride->getRideTypeDescriptor().flags.has(RtdFlag::isFlatRide))
            tile = firstTile(*track, tile);
    }
    else if (auto* door = ps.Element->asEntrance())
    {
        if (door->getEntranceType() == EntranceType::parkEntrance)
        {
            out.object = objects.GetLoadedObject(ObjectType::parkEntrance, door->getEntryIndex());
            out.sequence = int(door->getSequenceIndex());
            if (out.sequence != 0)
                tile += CoordsDirectionDelta[out.sequence == 1 ? DirectionNext(out.direction) : DirectionPrev(out.direction)];
        }
        else
        {
            auto* ride = GetRide(door->getRideIndex());
            out.object = ride == nullptr ? nullptr : ride->getStationObject();
            out.sequence = door->getEntranceType() == EntranceType::rideExit;
        }
    }
    else if (auto* small = ps.Element->asSmallScenery())
        out.object = objects.GetLoadedObject(ObjectType::smallScenery, small->getEntryIndex());
    else if (auto* large = ps.Element->asLargeScenery(); large != nullptr && large->getEntry() != nullptr)
    {
        out.sequence = large->getSequenceIndex();
        auto& tiles = large->getEntry()->tiles;
        if (size_t(out.sequence) >= tiles.size())
            return out;
        out.object = objects.GetLoadedObject(ObjectType::largeScenery, large->getEntryIndex());
        auto& offset = tiles[size_t(out.sequence)].offset;
        tile -= CoordsXY{ offset }.rotate(out.direction);
        out.z -= offset.z;
    }
    out.x = tile.x + 16, out.y = tile.y + 16;
    return out;
}

std::string pictureName(const Stance& stance, uint32_t image)
{
    if (image >= SPR_SCROLLING_TEXT_START && image < SPR_SCROLLING_TEXT_END)
        return "sign";
    uint32_t first = stance.object->GetBaseImageId();
    bool own = image >= first && image - first < stance.object->GetNumImages();
    return own ? "o" + std::to_string(image - first) : "g" + std::to_string(image);
}

using Pictures = std::unordered_map<std::string, ShapePicture>;

static Pictures read(const std::string& path, Lean* lean = nullptr)
{
    Pictures out;
    std::ifstream file(path);
    std::shared_ptr<std::vector<ShapeFace>> faces;
    for (std::string line; std::getline(file, line);)
    {
        std::istringstream words(line);
        std::string word;
        words >> word;
        if (word == "faces")
            faces = std::make_shared<std::vector<ShapeFace>>();
        else if (word == "picture")
        {
            std::string name;
            int view, sequence;
            words >> name >> view >> sequence;
            ShapePicture picture{ sequence, faces };
            picture.moves = bool(words >> picture.x >> picture.y);
            out[name + "/" + std::to_string(view)] = std::move(picture);
        }
        else if (word == "lean" && lean != nullptr)
            words >> lean->small >> lean->large;
        else if (word == "swing" && lean != nullptr)
        {
            std::string how;
            words >> lean->swing >> lean->pivot >> how;
            lean->how = how == "hangs" ? Swing::hangs
                : how == "turns"          ? Swing::turns
                : how == "spins"          ? Swing::spins
                : how == "upright"        ? Swing::upright
                                          : Swing::rolls;
        }
        else if (word.size() == 2 && faces != nullptr)
        {
            ShapeFace face{ static_cast<ShapeFace::Kind>(word[0]), static_cast<ShapeFace::Source>(word[1]), 0, 0, {} };
            if (face.source != ShapeFace::own)
                words >> face.u >> face.v;
            for (float n; words >> n;)
                face.corners.push_back(n);
            faces->push_back(std::move(face));
        }
    }
    return out;
}

namespace
{
    std::unordered_map<const Object*, Pictures> shapes;
    std::unordered_map<const Object*, Lean> leans;
    Pictures supports;
}

void forgetShapes()
{
    shapes.clear(), leans.clear();
    supports.clear();
}

bool isSupport(uint32_t image)
{
    if (supports.empty())
    {
        for (auto* file : { "supports", "stations", "lift" })
            supports.merge(read(gHome + "/shapes/track/" + file + ".txt"));
        supports.try_emplace("none");
    }
    return supports.contains("g" + std::to_string(image) + "/0");
}

const ShapePicture* supportPicture(uint32_t image, int rotation)
{
    auto found = supports.find("g" + std::to_string(image) + "/" + std::to_string(rotation));
    return found == supports.end() ? nullptr : &found->second;
}

const ShapePicture* shapePicture(const Stance& stance, uint32_t image, int view)
{
    if (stance.object == nullptr)
        return nullptr;
    auto [found, isNew] = shapes.try_emplace(stance.object);
    if (isNew)
        found->second = read(gHome + "/shapes/" + std::string(stance.object->GetIdentifier()) + ".txt", &leans[stance.object]);
    if (found->second.empty())
        return nullptr;
    auto picture = found->second.find(pictureName(stance, image) + "/" + std::to_string(view));
    return picture == found->second.end() ? nullptr : &picture->second;
}

Lean leanOf(const Stance& stance)
{
    auto found = leans.find(stance.object);
    return found == leans.end() ? Lean{} : found->second;
}
