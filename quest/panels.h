// The game's windows in the room, and the laser that works them. Included by app.cpp.
#pragma once

static V3 unit(V3 v)
{
    float l = sqrtf(dot(v, v));
    return l > 1e-6f ? v * (1 / l) : V3{ 0, 0, -1 };
}

// A place that panels are set out around: the head for floating ones, the park for those on the table.
struct Around
{
    V3 at{};
    float yaw = 0;
    V3 out(V3 p) const { return at + yawed(p, yaw); }
    V3 in(V3 p) const { return yawed(p - at, -yaw); }
};

struct Sheet
{
    Panel panel;
    GLuint texture = 0;
    uint32_t version = 0;
    int slot = -1;           // which of the set places it takes, or -1 once it has been moved by hand
    bool onTable = false;
    bool pinned = false; // to a place in the room
    V3 centre{}, normal{};   // in its Around
    V3 middle{}, right{}, up{}, facing{}; // in the room
    int tall = 0; // the height that its place was worked out for
    bool there = false;
};

struct Hand
{
    bool seen = false;
    V3 at{}, along{}; // where the controller points
    bool trigger = false, squeeze = false;
    float stickY = 0;
};
struct Hands
{
    Hand hand[2]; // left, right
    bool second = false, rotate = false, swap = false, again = false; // the B, A, Y and X buttons
    bool menu = false; // the left hand's menu button
};

static struct
{
    std::vector<Sheet> sheets;
    Around head, front;
    bool begun = false;
    bool amongRides = false; // the park is so big that it reaches the person
    bool onTable = false;
    int laser = 1; // the hand that points
    bool holding = false, holdingBySqueeze = false;
    uint32_t held = 0;
    float holdDistance = 0;
    V3 holdOffset{};
    uint32_t pressed = 0;     // the panel that a button went down on
    bool pressedPark = false;
    bool triggerBefore[2]{}, squeezeBefore[2]{};
    double wheelNext = 0;
    struct Kept
    {
        bool onTable, pinned;
        V3 centre, normal;
    };
    bool menu = false;
    std::set<uint32_t> hidden;
    std::map<int, Kept> kept; // where windows of each kind were last put by hand
    V3 beamFrom{}, beamTo{};
    bool beam = false, dot = false;
    bool busy[2]{}; // the hand is using a panel, so it leaves the park alone
} ui;

static Sheet* sheet(uint32_t id)
{
    for (auto& s : ui.sheets)
        if (s.panel.id == id)
            return &s;
    return nullptr;
}

static float halfAcross()
{
    return park.where().size * 16 * table.scale * float(M_SQRT2);
}

static void setPlace(Sheet& s, V3 centre, V3 normal)
{
    s.centre = centre, s.normal = unit(normal);
}

// Set places: the toolbar in the middle, windows to its left and right, further ones above or behind.
static void takeSlot(Sheet& s)
{
    float w = float(s.panel.width) * options.pixel, h = float(s.tall) * options.pixel;
    int n = s.slot;
    float side = n % 2 ? 1 : -1;
    float inner = .4f; // clear of the toolbar and of the windows between it and this one
    if (s.panel.role == Panel::window)
        for (auto& o : ui.sheets)
            if (&o != &s && o.there && o.panel.role == Panel::window && o.onTable == s.onTable && o.slot >= 0 && o.slot < n && o.slot % 2 == n % 2
                && (s.onTable || n < 4))
                inner += float(o.panel.width) * options.pixel + .03f;
    if (s.onTable)
    {
        const V3 lean{ 0, .8f, .6f };
        float depth = h * .8f, edge = halfAcross();
        if (s.panel.role == Panel::toolbar)
            return setPlace(s, { 0, .03f, edge + .06f }, lean);
        float x = side * (inner + w / 2), nearest = std::max(fabsf(x) - w / 2, 0.f);
        float back = std::max(edge - nearest + .03f, -edge);
        return setPlace(s, { x, .02f + h * .3f, back + depth / 2 }, lean);
    }
    auto arc = [&](float angle, float y, float far) {
        V3 c{ sinf(angle) * far, y, -cosf(angle) * far };
        setPlace(s, c, c * -1);
    };
    if (s.panel.role == Panel::toolbar)
        return arc(0, .02f, .8f);
    if (n < 4)
        return arc(side * (inner + w / 2) / .8f, -.02f - h * .2f, .8f);
    arc(n == 4 ? 0 : (n % 2 ? 1 : -1) * float((n - 3) / 2) * .6f, .16f + h / 2, .85f);
}

static void arrive(Sheet& s)
{
    s.tall = s.panel.height;
    s.onTable = ui.onTable, s.pinned = false;
    if (auto k = ui.kept.find(s.panel.kind); k != ui.kept.end() && s.panel.role != Panel::status)
    {
        bool taken = false;
        for (auto& o : ui.sheets)
            taken |= &o != &s && o.there && o.panel.kind == s.panel.kind;
        if (!taken)
        {
            s.onTable = k->second.onTable, s.pinned = k->second.pinned, s.slot = -1;
            return setPlace(s, k->second.centre, k->second.normal);
        }
    }
    bool used[64]{};
    for (auto& o : ui.sheets)
        if (&o != &s && o.there && o.slot >= 0 && o.slot < 64 && o.panel.role == Panel::window)
            used[o.slot] = true;
    s.slot = 0;
    while (s.panel.role == Panel::window && s.slot < 63 && used[s.slot])
        s.slot++;
}

static void setOutAgain()
{
    ui.kept.clear();
    ui.begun = false;
    for (auto& s : ui.sheets)
        s.there = false;
}

static void hideWindows(bool hide)
{
    ui.hidden.clear();
    for (auto& s : ui.sheets)
        if (hide && s.panel.role == Panel::window && s.panel.id != Interface::kMenu)
            ui.hidden.insert(s.panel.id);
}

static void showMenu(bool open);
static void useMenu(float x, float y);

static void turnTo(Sheet& s, V3 normal)
{
    s.facing = unit(normal);
    V3 across = cross({ 0, 1, 0 }, s.facing);
    s.right = dot(across, across) > 1e-4f ? unit(across) : yawed({ 1, 0, 0 }, ui.head.yaw);
    s.up = cross(s.facing, s.right);
}

static void beside(Sheet& s, const Sheet& parent, float x, float y, float raise)
{
    s.right = parent.right, s.up = parent.up, s.facing = parent.facing;
    float px = options.pixel;
    s.middle = parent.middle + parent.right * ((x + float(s.panel.width - parent.panel.width) / 2) * px)
        - parent.up * ((y + float(s.panel.height - parent.panel.height) / 2) * px) + parent.facing * raise;
}

static void takePanels(V3 head, V3 facing, float dt)
{
    auto now = park.panels();
    // A window that opens while others are hidden brings them all back.
    auto hideable = [](const Panel& p) { return p.role == Panel::window && p.id != Interface::kMenu; };
    if (std::any_of(now.begin(), now.end(), [&](auto& p) { return hideable(p) && !ui.hidden.count(p.id); }) || std::none_of(now.begin(), now.end(), hideable))
        ui.hidden.clear();
    std::erase_if(now, [](auto& p) { return ui.hidden.count(p.id) != 0; });
    std::vector<Sheet> next;
    next.reserve(now.size());
    for (auto& p : now)
    {
        Sheet s;
        if (auto* old = sheet(p.id))
            s = *old, old->texture = 0;
        s.panel = std::move(p);
        next.push_back(std::move(s));
    }
    for (auto& s : ui.sheets)
        if (s.texture)
            glDeleteTextures(1, &s.texture);
    ui.sheets = std::move(next);

    for (auto& s : ui.sheets)
        if (s.version != s.panel.version)
        {
            auto& p = s.panel;
            if (s.texture)
                glDeleteTextures(1, &s.texture);
            int levels = 3;
            glGenTextures(1, &s.texture);
            glBindTexture(GL_TEXTURE_2D, s.texture);
            glTexStorage2D(GL_TEXTURE_2D, levels, GL_SRGB8_ALPHA8, p.width, p.height);
            glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, p.width, p.height, GL_RGBA, GL_UNSIGNED_BYTE, p.pixels->data());
            glGenerateMipmap(GL_TEXTURE_2D);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
            s.version = p.version;
        }

    // Both arrangements follow a person who walks round the table, but hold still for small moves.
    V3 toPark = table.at - head;
    toPark.y = facing.y = 0;
    float reach = sqrtf(dot(toPark, toPark));
    V3 ahead = reach > .15f && reach < 2.5f ? unit(toPark) : unit(facing);
    float yaw = atan2f(-ahead.x, -ahead.z);
    static bool walking, swinging;
    V3 gone = head - ui.head.at;
    float far = sqrtf(gone.x * gone.x + gone.z * gone.z), off = remainderf(yaw - ui.front.yaw, 2 * float(M_PI));
    bool free = !ui.holding && !ui.pressed && !ui.pressedPark;
    walking = free && (walking ? far > .03f || fabsf(gone.y) > .03f : far > .55f || fabsf(gone.y) > .35f);
    swinging = free && (swinging ? fabsf(off) > .03f : fabsf(off) > .8f);
    float ease = 1 - expf(-dt * 6);
    if (!ui.begun)
        ui.begun = true, ui.head = { head, yaw }, ui.front.yaw = yaw;
    if (walking)
        ui.head.at = ui.head.at + gone * ease, ui.head.yaw += remainderf(yaw - ui.head.yaw, 2 * float(M_PI)) * ease;
    if (swinging)
        ui.front.yaw += off * ease;
    ui.front.at = table.at + V3{ 0, 24 * kTrueHeight * table.scale, 0 };
    // A park too big to stand clear of: the windows on it stay in front of the person, raised off the ground.
    float inside = halfAcross() + .45f - reach;
    ui.amongRides = inside > 0;
    if (inside > 0)
    {
        V3 near = ui.head.at - yawed({ 0, 0, halfAcross() + .45f }, ui.front.yaw);
        ui.front.at = { near.x, ui.front.at.y + std::min(inside * .5f, .2f), near.z };
    }

    for (auto& s : ui.sheets)
        if (!s.there && s.panel.role <= Panel::toolbar)
            arrive(s), s.there = true;
    for (auto& s : ui.sheets)
    {
        if (s.panel.role > Panel::toolbar)
            continue;
        if (s.onTable && s.slot >= 0)
            s.tall = std::max(s.tall, s.panel.height);
        if (s.slot >= 0)
            takeSlot(s);
        static const Around still;
        auto& a = s.pinned ? still : s.onTable ? ui.front : ui.head;
        s.middle = a.out(s.centre);
        turnTo(s, yawed(s.normal, a.yaw));
        s.middle = s.middle + s.up * (float(s.tall - s.panel.height) / 2 * options.pixel);
    }
    Sheet* bar = nullptr;
    for (auto& s : ui.sheets)
        if (s.panel.role == Panel::toolbar)
            bar = &s;
    for (auto& s : ui.sheets)
    {
        if (s.panel.role == Panel::status && bar)
            beside(s, *bar, float(s.panel.x), s.panel.x > 0 && !bar->onTable ? -float(s.panel.height) - 4 : bar->onTable ? 32.f : -float(s.panel.height) - 4, 0);
        else if (s.panel.role == Panel::attached)
        {
            if (auto* parent = sheet(s.panel.parent); parent && parent->panel.role != Panel::attached)
                beside(s, *parent, float(s.panel.x - parent->panel.x), float(s.panel.y - parent->panel.y), .006f), s.there = true;
        }
        else if (s.panel.role == Panel::notice && (!s.there || s.panel.kind == 41))
        {
            s.middle = ui.beamTo + unit(head - ui.beamTo) * .1f + V3{ 0, .05f + float(s.panel.height) * options.pixel / 2, 0 };
            turnTo(s, head - s.middle), s.there = true;
        }
        else if (s.panel.role == Panel::keyboard)
        {
            V3 across = yawed({ 0, 0, -1 }, ui.head.yaw);
            s.middle = head + across * .5f + V3{ 0, -.32f, 0 };
            if (!s.there)
                s.centre = ui.head.in(s.middle), s.there = true;
            s.middle = ui.head.out(s.centre);
            turnTo(s, head - s.middle);
        }
    }
}

// Where a ray meets a panel's plane, in game pixels from its top left corner.
static float meets(const Sheet& s, V3 from, V3 along, float& x, float& y)
{
    float down = dot(along, s.facing);
    if (down > -1e-4f)
        return -1;
    float t = dot(s.middle - from, s.facing) / down;
    V3 p = from + along * t - s.middle;
    x = dot(p, s.right) / options.pixel + float(s.panel.width) / 2;
    y = float(s.panel.height) / 2 - dot(p, s.up) / options.pixel;
    return t;
}

static void moveHeld(Sheet& s, V3 from, V3 along, V3 head)
{
    V3 middle = from + along * ui.holdDistance + ui.holdOffset;
    V3 local = ui.front.in(middle);
    float edge = halfAcross() + .35f;
    s.slot = -1, s.tall = s.panel.height;
    s.onTable = local.y < .16f && local.y > -.4f && fabsf(local.x) < edge + .3f && fabsf(local.z) < edge;
    s.pinned = !s.onTable && options.pinned;
    if (s.onTable)
    {
        float h = float(s.panel.height) * options.pixel;
        local.y = .02f + h * .3f;
        V3 to = ui.front.in(head) - local;
        to.y = 0;
        setPlace(s, local, unit(to) * .6f + V3{ 0, .8f, 0 });
    }
    else if (s.pinned)
    {
        V3 to = head - middle;
        to.y = 0; // upright, as on a wall
        setPlace(s, middle, to);
    }
    else
        setPlace(s, ui.head.in(middle), yawed(head - middle, -ui.head.yaw));
    ui.kept[s.panel.kind] = { s.onTable, s.pinned, s.centre, s.normal };
}

static void useHands(const Hands& in, V3 head, V3 facing, float dt)
{
    if (in.again)
        setOutAgain();
    if (in.menu)
        ui.menu = !ui.menu;
    showMenu(ui.menu);
    if (in.swap)
        ui.onTable = !ui.onTable, setOutAgain();
    if (int tile = park.sentTo.exchange(-1); tile >= 0)
        if (V3 spot = table.toRoom({ float(tile % 1024 * 32), float(tile / 1024 * 32), park.ground }), off = spot - head;
            halfAcross() > 1 || sqrtf(off.x * off.x + off.z * off.z) > 1.5f)
        {
            V3 ahead = yawed({ 0, 0, -.8f }, ui.head.yaw) - off;
            table.at = table.at + V3{ ahead.x, 0, ahead.z };
        }
    takePanels(head, facing, dt);

    for (int h = 0; h < 2; h++)
        if (in.hand[h].trigger && !ui.triggerBefore[h] && !ui.holding && !ui.pressed && !ui.pressedPark)
            ui.laser = h;
    const Hand& hand = in.hand[ui.laser];
    bool press = hand.trigger && !ui.triggerBefore[ui.laser], squeeze = hand.squeeze && !ui.squeezeBefore[ui.laser];
    for (int h = 0; h < 2; h++)
        ui.triggerBefore[h] = in.hand[h].trigger, ui.squeezeBefore[h] = in.hand[h].squeeze, ui.busy[h] = false;

    Pointer p;
    p.left = hand.trigger, p.right = in.second && !hand.trigger, p.rotatePiece = in.rotate;
    ui.beam = ui.dot = false;
    bool carrying = hand.squeeze && !squeeze && !(ui.holding && ui.holdingBySqueeze);
    if (!hand.seen)
    {
        ui.holding = false, ui.pressed = 0, ui.pressedPark = false;
        return park.point({});
    }
    V3 from = hand.at, along = unit(hand.along);

    if (ui.holding)
    {
        auto* s = sheet(ui.held);
        if (!s || !(ui.holdingBySqueeze ? hand.squeeze : hand.trigger))
            ui.holding = false;
        else
        {
            ui.holdDistance = std::clamp(ui.holdDistance + hand.stickY * dt * .8f, .15f, 3.f);
            moveHeld(*s, from, along, head);
            ui.beam = ui.busy[ui.laser] = true, ui.beamFrom = from, ui.beamTo = from + along * ui.holdDistance;
        }
        return park.point({});
    }

    Sheet* over = nullptr;
    float nearest = 1e9f, x = 0, y = 0;
    if (ui.pressed && (p.left || p.right))
    {
        over = sheet(ui.pressed);
        if (over)
            nearest = meets(*over, from, along, x, y);
        if (nearest < 0)
            over = nullptr;
    }
    else if (!ui.pressedPark && !carrying)
        for (auto& s : ui.sheets)
        {
            float sx, sy, t = meets(s, from, along, sx, sy);
            if (t < 0 || t > nearest || sx < 0 || sy < 0 || sx >= float(s.panel.width) || sy >= float(s.panel.height) || !s.there)
                continue;
            if (s.panel.pixels->at(size_t(sy) * size_t(s.panel.width) + size_t(sx)) >> 24 == 0)
                continue;
            over = &s, nearest = t, x = sx, y = sy;
        }
    if (!p.left && !p.right)
        ui.pressed = 0, ui.pressedPark = false;

    ui.beam = true, ui.beamFrom = from;
    if (over)
    {
        ui.beamTo = from + along * nearest, ui.dot = ui.busy[ui.laser] = true;
        bool title = press && over->panel.titleHeight > 0 && y < float(over->panel.titleHeight)
            && !(x >= float(over->panel.closeFrom) && x < float(over->panel.closeTo));
        bool movable = over->panel.role <= Panel::toolbar;
        if ((title || squeeze) && movable)
        {
            ui.holding = true, ui.holdingBySqueeze = squeeze && !title, ui.held = over->panel.id;
            ui.holdDistance = nearest, ui.holdOffset = over->middle - ui.beamTo;
            return park.point({});
        }
        if (p.left || p.right)
            ui.pressed = over->panel.id;
        if (over->panel.id == Interface::kMenu)
        {
            if (press && y < float(over->panel.titleHeight))
                ui.menu = false;
            else if (press)
                useMenu(x, y);
            return park.point({});
        }
        p.over = Pointer::panel, p.panelId = over->panel.id, p.x = x, p.y = y;
        if (fabsf(hand.stickY) > .4f && seconds() > ui.wheelNext)
            p.wheel = hand.stickY > 0 ? 1 : -1, ui.wheelNext = seconds() + .1;
    }
    else if (!carrying)
    {
        if (p.left || p.right)
            ui.pressedPark = true;
        p.over = Pointer::park;
        V3 o = table.toGame(from), d = table.toGame(from + along) - o;
        p.origin[0] = o.x, p.origin[1] = o.y, p.origin[2] = o.z;
        V3 eye = table.toGame(head);
        p.eye[0] = eye.x, p.eye[1] = eye.y;
        p.direction[0] = d.x, p.direction[1] = d.y, p.direction[2] = d.z;
        float t = park.hitDistance;
        ui.dot = t > 0;
        ui.beamTo = from + along * (t > 0 ? t : 1.5f);
    }
    else
        ui.beam = false;
    park.point(p);
}

// ---- Drawing them ----

static const char* quadVertex = R"(#version 320 es
#extension GL_OVR_multiview2 : require
layout(num_views = 2) in;
uniform highp mat4 eyes[2];
uniform highp vec3 corner, across, down;
out highp vec2 at;
void main() {
    at = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    gl_Position = eyes[gl_ViewID_OVR] * vec4(corner + across * at.x + down * at.y, 1.0);
})";
static const char* quadFragment = R"(#version 320 es
precision highp float;
uniform mediump sampler2D picture;
uniform vec4 colour;
uniform int shape;
in highp vec2 at;
out vec4 result;
void main() {
    if (shape == 0) {
        vec2 size = vec2(textureSize(picture, 0)), p = at * size, wide = max(fwidth(p), 1e-4);
        vec2 edge = floor(p + 0.5) + clamp((p - floor(p + 0.5)) / wide, -0.5, 0.5);
        vec4 c = texture(picture, edge / size);
        if (c.a < 0.02) discard;
        result = c;
    } else if (shape == 1)
        result = colour * (1.0 - at.y * 0.6);
    else {
        float d = length(at - 0.5) * 2.0, w = fwidth(d);
        float a = 1.0 - smoothstep(1.0 - w, 1.0, d);
        result = colour * a;
        if (d < 0.6) result.rgb = vec3(result.a);
    }
})";

static struct
{
    GLuint id = 0, empty = 0;
    GLint eyes, corner, across, down, colour, shape;
} quad;

static void panelsStart()
{
    quad.id = glCreateProgram();
    glAttachShader(quad.id, compile(GL_VERTEX_SHADER, quadVertex, 0));
    glAttachShader(quad.id, compile(GL_FRAGMENT_SHADER, quadFragment, 0));
    glLinkProgram(quad.id);
    GLint good;
    glGetProgramiv(quad.id, GL_LINK_STATUS, &good);
    if (!good)
        printf("the panel shaders did not link\n"), leave();
    auto find = [](const char* name) { return glGetUniformLocation(quad.id, name); };
    quad.eyes = find("eyes"), quad.corner = find("corner"), quad.across = find("across"), quad.down = find("down");
    quad.colour = find("colour"), quad.shape = find("shape");
    glGenVertexArrays(1, &quad.empty);
}

static void drawPanels(const XrView v[2])
{
    M4 eyes[2] = { eyeMatrix(v[0]), eyeMatrix(v[1]) };
    V3 head = (xyz(v[0].pose.position) + xyz(v[1].pose.position)) * .5f;
    glUseProgram(quad.id);
    glBindVertexArray(quad.empty);
    glUniformMatrix4fv(quad.eyes, 2, GL_FALSE, eyes[0].m);
    if (ui.amongRides)
        glClear(GL_DEPTH_BUFFER_BIT); // so that trees and rides do not hide the windows
    glEnable(GL_DEPTH_TEST);
    glEnable(GL_BLEND);
    glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
    auto draw = [](V3 corner, V3 across, V3 down, int shape) {
        glUniform3f(quad.corner, corner.x, corner.y, corner.z);
        glUniform3f(quad.across, across.x, across.y, across.z);
        glUniform3f(quad.down, down.x, down.y, down.z);
        glUniform1i(quad.shape, shape);
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    };
    for (auto& s : ui.sheets)
    {
        if (!s.there && s.panel.role != Panel::status)
            continue;
        V3 across = s.right * (float(s.panel.width) * options.pixel), down = s.up * (-float(s.panel.height) * options.pixel);
        glBindTexture(GL_TEXTURE_2D, s.texture);
        draw(s.middle - (across + down) * .5f, across, down, 0);
    }
    glDepthMask(GL_FALSE);
    if (ui.beam)
    {
        V3 way = ui.beamTo - ui.beamFrom, wide = unit(cross(way, head - ui.beamFrom)) * .0025f;
        glUniform4f(quad.colour, .5f, .45f, .15f, .6f);
        draw(ui.beamFrom - wide * .5f, wide, way, 1);
    }
    if (ui.dot)
    {
        V3 n = unit(head - ui.beamTo), r = unit(cross({ 0, 1, 0 }, n)) * .012f, u = cross(n, r);
        glUniform4f(quad.colour, .9f, .35f, .02f, 1);
        glDisable(GL_DEPTH_TEST);
        draw(ui.beamTo - (r - u) * .5f, r, u * -1, 2);
        glEnable(GL_DEPTH_TEST);
    }
    glDepthMask(GL_TRUE);
    glDisable(GL_BLEND);
    glBindVertexArray(0);
}
