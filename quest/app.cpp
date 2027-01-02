// Draws the live park on a table in the room you see through the headset.
#include "park.h"
#include "sound.h"
#include "../engine/rigs.h"

#include <EGL/egl.h>
#include <GLES3/gl32.h>
#include <algorithm>
#include <android_native_app_glue.h>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <map>
#include <set>
#include <time.h>
#include <unistd.h>
#define XR_USE_PLATFORM_ANDROID
#define XR_USE_GRAPHICS_API_OPENGL_ES
#include <openxr/openxr.h>
#include <openxr/openxr_platform.h>

static android_app* app;
static LivePark park;

static double seconds()
{
    timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return double(t.tv_sec) + double(t.tv_nsec) * 1e-9;
}

[[noreturn]] static void leave()
{
    fflush(stdout);
    ANativeActivity_finish(app->activity);
    usleep(500000);
    _exit(0);
}

// ---- Options, from options.txt beside the log ----

static struct Options
{
    std::string park = "Six Flags Magic Mountain.SC6";
    bool resume = true;
    Region region;
    float tile = 0; // metres, or 0 to fit the park on a table
    float pixel = .0012f; // metres to a pixel of the game's windows
    float rate = 72, sharpness = 1;
    float zoom = 1, turn = 1; // speeds of the sticks
    bool reversed = false, zoomLeft = false, aboutLaser = true;
    bool locked = false; // the park stays where it is
    bool pinned = false; // windows moved by hand stay there in the room
    int pixelLook = 0;
} options;

static void readOptions(const std::string& name)
{
    std::ifstream in(name);
    for (std::string line; std::getline(in, line);)
    {
        auto at = line.find('=');
        if (at == std::string::npos)
            continue;
        std::string key = line.substr(0, at), value = line.substr(at + 1);
        float number = float(atof(value.c_str()));
        if (key == "park")
            options.park = value, options.resume = false;
        else if (key == "resume")
            options.resume = number != 0;
        else if (key == "x")
            options.region.x = int(number);
        else if (key == "y")
            options.region.y = int(number);
        else if (key == "size")
            options.region.size = int(number);
        else if (key == "layers")
            options.region.layers = int(number);
        else if (key == "tile_mm")
            options.tile = number / 1000;
        else if (key == "panel_mm")
            options.pixel = number / 1000;
        else if (key == "zoom_speed")
            options.zoom = number;
        else if (key == "turn_speed")
            options.turn = number;
        else if (key == "turn_reversed")
            options.reversed = number != 0;
        else if (key == "zoom_left")
            options.zoomLeft = number != 0;
        else if (key == "about_laser")
            options.aboutLaser = number != 0;
        else if (key == "locked")
            options.locked = number != 0;
        else if (key == "pinned")
            options.pinned = number != 0;
        else if (key == "ride_light")
            gRigLook = RigLook(std::clamp(int(number), 0, 2));
        else if (key == "pixel_look")
            options.pixelLook = std::clamp(int(number), 0, 4);
        else if (key == "rate")
            options.rate = number;
        else if (key == "sharpness")
            options.sharpness = number;
        else
            printf("options.txt: do not know %s\n", key.c_str());
    }
}

// ---- Small mathematics ----

struct V3
{
    float x, y, z;
};
static V3 operator+(V3 a, V3 b) { return { a.x + b.x, a.y + b.y, a.z + b.z }; }
static V3 operator-(V3 a, V3 b) { return { a.x - b.x, a.y - b.y, a.z - b.z }; }
static V3 operator*(V3 a, float k) { return { a.x * k, a.y * k, a.z * k }; }
static float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V3 cross(V3 a, V3 b) { return { a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x }; }
static V3 xyz(const XrVector3f& v) { return { v.x, v.y, v.z }; }
static V3 turn(const XrQuaternionf& q, V3 v)
{
    V3 u{ q.x, q.y, q.z }, t = cross(u, v) * 2;
    return v + t * q.w + cross(u, t);
}
static V3 yawed(V3 v, float a)
{
    float c = cosf(a), s = sinf(a);
    return { c * v.x + s * v.z, v.y, c * v.z - s * v.x };
}

struct M4
{
    float m[16]; // by column
};
static M4 operator*(const M4& a, const M4& b)
{
    M4 o;
    for (int c = 0; c < 4; c++)
        for (int r = 0; r < 4; r++)
            o.m[c * 4 + r] = a.m[r] * b.m[c * 4] + a.m[4 + r] * b.m[c * 4 + 1] + a.m[8 + r] * b.m[c * 4 + 2] + a.m[12 + r] * b.m[c * 4 + 3];
    return o;
}

constexpr float kNear = .05f, kFar = 30;

static M4 eyeMatrix(const XrView& v)
{
    float l = tanf(v.fov.angleLeft), r = tanf(v.fov.angleRight), d = tanf(v.fov.angleDown), u = tanf(v.fov.angleUp);
    M4 lens{ { 2 / (r - l), 0, 0, 0, 0, 2 / (u - d), 0, 0, (r + l) / (r - l), (u + d) / (u - d), -(kFar + kNear) / (kFar - kNear), -1, 0, 0,
               -2 * kFar * kNear / (kFar - kNear), 0 } };
    V3 x = turn(v.pose.orientation, { 1, 0, 0 }), y = turn(v.pose.orientation, { 0, 1, 0 }), z = turn(v.pose.orientation, { 0, 0, 1 });
    V3 p = xyz(v.pose.position);
    M4 view{ { x.x, y.x, z.x, 0, x.y, y.y, z.y, 0, x.z, y.z, z.z, 0, -dot(x, p), -dot(y, p), -dot(z, p), 1 } };
    return lens * view;
}

// ---- Where the park stands in the room ----

constexpr float kTableWide = .9f; // metres along each side of the park

static struct Table
{
    V3 at{ 0, .75f, 0 }; // the middle of the park's underside
    float yaw = 0, scale = .01f / 32;

    V3 middle() const
    {
        auto r = park.where();
        return { (r.x + r.size / 2.f) * 32, (r.y + r.size / 2.f) * 32, park.ground };
    }
    V3 toRoom(V3 g) const
    {
        V3 m = middle();
        return at + yawed(V3{ g.x - m.x, (g.z - m.z) * kTrueHeight, m.y - g.y } * scale, yaw);
    }
    V3 toGame(V3 w) const
    {
        V3 m = middle(), p = yawed(w - at, -yaw) * (1 / scale);
        return { m.x + p.x, m.y - p.z, m.z + p.y / kTrueHeight };
    }
    M4 matrix() const
    {
        V3 o = toRoom({ 0, 0, 0 }), x = toRoom({ 1, 0, 0 }) - o, y = toRoom({ 0, 1, 0 }) - o, z = toRoom({ 0, 0, 1 }) - o;
        return { { x.x, x.y, x.z, 0, y.x, y.y, y.z, 0, z.x, z.y, z.z, 0, o.x, o.y, o.z, 1 } };
    }
    void fit()
    {
        scale = (options.tile > 0 ? options.tile : kTableWide / float(park.where().size)) / 32;
    }
    void place(V3 head, V3 facing)
    {
        facing.y = 0;
        float length = sqrtf(dot(facing, facing));
        facing = length > .01f ? facing * (1 / length) : V3{ 0, 0, -1 };
        float half = park.where().size * 32 * scale / 2;
        at = head + facing * (half * 1.2f + .45f);
        at.y = std::min(.75f, head.y - .35f);
        yaw = atan2f(-facing.x, -facing.z) + float(M_PI) * -.75f;
    }
} table;

// ---- Graphics ----

static EGLDisplay display;
static EGLConfig config;
static EGLContext context;

static void graphicsStart()
{
    display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    eglInitialize(display, nullptr, nullptr);
    const EGLint want[] = { EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8,
                            EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_NONE };
    EGLint n = 0;
    eglChooseConfig(display, want, &config, 1, &n);
    const EGLint version[] = { EGL_CONTEXT_MAJOR_VERSION, 3, EGL_CONTEXT_MINOR_VERSION, 2, EGL_NONE };
    context = eglCreateContext(display, config, EGL_NO_CONTEXT, version);
    const EGLint size[] = { EGL_WIDTH, 16, EGL_HEIGHT, 16, EGL_NONE };
    EGLSurface surface = eglCreatePbufferSurface(display, config, size);
    if (n < 1 || !context || !eglMakeCurrent(display, surface, surface, context))
        printf("graphics did not start: 0x%x\n", eglGetError()), leave();
    printf("graphics: %s, %s\n", glGetString(GL_RENDERER), glGetString(GL_VERSION));
}

static const char* vertexCode = R"(#version 320 es
#extension GL_OVR_multiview2 : require
layout(num_views = 2) in;
layout(location = 0) in highp vec3 at;
layout(location = 1) in highp uvec4 picture;
layout(location = 2) in highp ivec2 across;
layout(location = 3) in highp uvec2 tile;
uniform highp mat4 eyes[2];
uniform highp vec4 viewer; // x and y of the head, then the same held still while it only sways
out highp vec3 uv;
void main() {
    if (picture.w > 0u) {
        highp vec2 to = viewer.zw - (vec2(tile) * 32.0 + 16.0);
        uint seen = to.y >= 0.0 ? (to.x >= 0.0 ? 1u : 2u) : (to.x >= 0.0 ? 4u : 3u);
        if (seen != picture.w) {
            uv = vec3(0.0);
            gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
            return;
        }
    }
    highp vec2 ahead = viewer.xy - at.xy;
    ahead /= max(length(ahead), 0.001);
    highp vec2 turned = vec2(across) / float(TURN_STEPS);
    highp vec3 place = vec3(at.xy + ahead * turned.y + vec2(-ahead.y, ahead.x) * turned.x, at.z);
    uv = vec3(vec2(picture.xy) / float(UV_STEPS * ATLAS_SIZE), float(picture.z));
    gl_Position = eyes[gl_ViewID_OVR] * vec4(place, 1.0);
})";

static const char* fragmentCode = R"(#version 320 es
precision highp float;
uniform mediump sampler2DArray atlas;
in highp vec3 uv;
uniform int least; // samples covered: a coarse pixel has only one, so half of it must be
out vec4 colour;
void main() {
    vec4 c = texture(atlas, uv, least > 1 ? -1.0 : 0.0);
#if PASS == 0
    colour = vec4(c.rgb, 1.0);
#elif PASS != 2
    int covered = int(c.a * 4.0 + 0.6);
    if (covered < least) discard;
    colour = vec4(c.rgb / c.a, 1.0) * (PASS == 3 ? FAINT : 1.0);
    gl_SampleMask[0] = covered == 1 ? 1 : covered == 2 ? 9 : covered == 3 ? 13 : 15;
#else
    colour = c;
#endif
})";

static GLuint compile(GLenum kind, const char* code, int pass)
{
    std::string text = code;
    char lines[240];
    snprintf(lines, sizeof lines, "\n#define PASS %d\n#define UV_STEPS %d\n#define ATLAS_SIZE %d\n#define TURN_STEPS %d\n#define FAINT %.2f\n", pass, kUvSteps, kAtlasSize, kTurnSteps,
             kFaint);
    auto after = text.find("precision");
    if (after == std::string::npos)
        after = text.find("layout");
    text.insert(after, lines);
    GLuint s = glCreateShader(kind);
    const char* p = text.c_str();
    glShaderSource(s, 1, &p, nullptr);
    glCompileShader(s);
    GLint good;
    glGetShaderiv(s, GL_COMPILE_STATUS, &good);
    if (!good)
    {
        char why[2000];
        glGetShaderInfoLog(s, sizeof why, nullptr, why);
        printf("shader: %s\n", why);
        leave();
    }
    return s;
}

static struct Program
{
    GLuint id;
    GLint eyes, viewer, least;
} programs[PASSES];
static GLuint atlas;

static int drawnTriangles;

struct Drawn
{
    GLuint array = 0, vertices = 0, indices = 0;
    int first[PASSES] = {}, count[PASSES] = {};

    void set(const Mesh& mesh)
    {
        if (!array)
        {
            glGenVertexArrays(1, &array);
            glGenBuffers(1, &vertices);
            glGenBuffers(1, &indices);
            glBindVertexArray(array);
            glBindBuffer(GL_ARRAY_BUFFER, vertices);
            glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, indices);
            glEnableVertexAttribArray(0);
            glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex), nullptr);
            glEnableVertexAttribArray(1);
            glVertexAttribIPointer(1, 4, GL_UNSIGNED_SHORT, sizeof(Vertex), reinterpret_cast<void*>(offsetof(Vertex, u)));
            glEnableVertexAttribArray(2);
            glVertexAttribIPointer(2, 2, GL_SHORT, sizeof(Vertex), reinterpret_cast<void*>(offsetof(Vertex, side)));
            glEnableVertexAttribArray(3);
            glVertexAttribIPointer(3, 2, GL_UNSIGNED_SHORT, sizeof(Vertex), reinterpret_cast<void*>(offsetof(Vertex, tileX)));
        }
        glBindVertexArray(array);
        glBindBuffer(GL_ARRAY_BUFFER, vertices);
        glBufferData(GL_ARRAY_BUFFER, GLsizeiptr(mesh.vertices.size() * sizeof(Vertex)), mesh.vertices.data(), GL_DYNAMIC_DRAW);
        static std::vector<uint32_t> all;
        all.clear();
        for (int p = 0; p < PASSES; p++)
        {
            first[p] = int(all.size()), count[p] = int(mesh.triangles[p].size());
            all.insert(all.end(), mesh.triangles[p].begin(), mesh.triangles[p].end());
        }
        glBufferData(GL_ELEMENT_ARRAY_BUFFER, GLsizeiptr(all.size() * 4), all.data(), GL_DYNAMIC_DRAW);
        glBindVertexArray(0);
    }
    void drop()
    {
        glDeleteVertexArrays(1, &array);
        glDeleteBuffers(1, &vertices);
        glDeleteBuffers(1, &indices);
        *this = {};
    }
    void draw(int pass) const
    {
        if (count[pass] == 0)
            return;
        drawnTriangles += count[pass] / 3;
        glBindVertexArray(array);
        glDrawElements(GL_TRIANGLES, count[pass], GL_UNSIGNED_INT, reinterpret_cast<void*>(size_t(first[pass]) * 4));
    }
};

static std::vector<std::array<Drawn, 8>> chunks; // of each rotation, what only it shows, then what shows always
static Drawn movers[3];
static int mover;

static uint32_t eyeWidth, eyeHeight;
static void drawPark(const XrView v[2], bool small);
static void drawPanels(const XrView v[2]);
#include "pixels.h"

static void drawingStart()
{
    for (int p = 0; p < PASSES; p++)
    {
        GLuint id = glCreateProgram();
        glAttachShader(id, compile(GL_VERTEX_SHADER, vertexCode, p));
        glAttachShader(id, compile(GL_FRAGMENT_SHADER, fragmentCode, p));
        glLinkProgram(id);
        GLint good;
        glGetProgramiv(id, GL_LINK_STATUS, &good);
        if (!good)
            printf("the shaders did not link\n"), leave();
        programs[p] = { id, glGetUniformLocation(id, "eyes"), glGetUniformLocation(id, "viewer"), glGetUniformLocation(id, "least") };
    }
    glGenTextures(1, &atlas);
    glBindTexture(GL_TEXTURE_2D_ARRAY, atlas);
    glTexStorage3D(GL_TEXTURE_2D_ARRAY, kAtlasLevels, GL_SRGB8_ALPHA8, kAtlasSize, kAtlasSize, options.region.layers);
    glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR);
    glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glTexParameterf(GL_TEXTURE_2D_ARRAY, 0x84FE /* GL_TEXTURE_MAX_ANISOTROPY_EXT */, 2);
    chunks.resize(size_t(park.chunks()));
    coarse.start();
}

static void takeUpdates(double budget)
{
    static int fitted;
    if (int size = park.where().size; park.ready && fitted != size)
        fitted = size, table.fit();
    double end = seconds() + budget;
    static Update newest;
    static std::vector<std::tuple<size_t, size_t, Drawn>> waiting; // to appear in one go
    bool moved = false;
    for (Update u; seconds() < end && park.take(u);)
    {
        if (u.kind == Update::picture)
        {
            glBindTexture(GL_TEXTURE_2D_ARRAY, atlas);
            for (int l = 0; l < kAtlasLevels; l++)
                glTexSubImage3D(GL_TEXTURE_2D_ARRAY, l, u.image.x >> l, u.image.y >> l, u.image.layer, u.image.width >> l, u.image.height >> l, 1,
                                GL_RGBA, GL_UNSIGNED_BYTE, u.image.levels[size_t(l)].data());
        }
        else if (u.kind == Update::fixed)
        {
            size_t part = size_t(u.rotation + 4 * u.always);
            if (u.together)
                waiting.emplace_back(size_t(u.chunk), part, Drawn{}), std::get<2>(waiting.back()).set(u.mesh);
            else
                chunks[size_t(u.chunk)][part].set(u.mesh);
        }
        else if (u.kind == Update::showTogether)
        {
            for (auto& [chunk, part, drawn] : waiting)
                chunks[chunk][part].drop(), chunks[chunk][part] = drawn;
            waiting.clear();
        }
        else
            newest = std::move(u), moved = true;
    }
    if (moved)
        mover = (mover + 1) % 3, movers[mover].set(newest.mesh);
}

static void drawPark(const XrView v[2], bool small)
{
    M4 model = table.matrix(), eyes[2] = { eyeMatrix(v[0]) * model, eyeMatrix(v[1]) * model };
    if (small)
        coarse.hold(eyes);
    V3 head = table.toGame((xyz(v[0].pose.position) + xyz(v[1].pose.position)) * .5f);

    float sway = .02f / table.scale, dx = head.x - park.eyeX, dy = head.y - park.eyeY, gone = sqrtf(dx * dx + dy * dy);
    if (gone > sway)
        park.eyeX = park.eyeX + dx * (1 - sway / gone), park.eyeY = park.eyeY + dy * (1 - sway / gone);

    // Heard from the spot of land looked at. When the gaze misses the park, from where it comes closest to the middle.
    auto shown = park.where();
    float west = shown.x * 32.f, north = shown.y * 32.f, wide = shown.size * 32.f - 1;
    V3 eye = xyz(v[0].pose.position), ahead = table.toGame(eye + turn(v[0].pose.orientation, { 0, 0, -1 })) - table.toGame(eye);
    float far = ahead.z < 0 ? (park.ground - head.z) / ahead.z : -1;
    V3 spot = head + ahead * far;
    if (far < 0 || spot.x < west || spot.y < north || spot.x > west + wide || spot.y > north + wide)
        spot = head + ahead * std::max(0.f, dot(table.middle() - head, ahead) / dot(ahead, ahead));
    park.earX = std::clamp(spot.x, west, west + wide), park.earY = std::clamp(spot.y, north, north + wide);
    V3 off{ head.x - park.earX, head.y - park.earY, (head.z - park.ground) * kTrueHeight };
    park.earDistance = sqrtf(dot(off, off));

    static std::vector<const Drawn*> visible, oneSided;
    visible.clear(), oneSided.clear();
    auto r = park.where();
    int across = park.across();
    for (int c = 0; c < across * across; c++)
    {
        float half = LivePark::kChunk * 16.f;
        V3 middle{ r.x * 32 + (float(c % across) * 2 + 1) * half, r.y * 32 + (float(c / across) * 2 + 1) * half, park.ground + 150.f };
        bool seen = false;
        for (auto& e : eyes)
        {
            float radius = 480, *m = e.m;
            bool in = true;
            for (int side = 0; side < 4 && in; side++)
            {
                float s = side & 1 ? -1 : 1;
                int row = side / 2;
                float a = m[3] + s * m[row], b = m[7] + s * m[4 + row], d = m[11] + s * m[8 + row], w = m[15] + s * m[12 + row];
                in = a * middle.x + b * middle.y + d * middle.z + w > -radius * sqrtf(a * a + b * b + d * d);
            }
            seen |= in;
        }
        if (seen)
            for (int rotation = 0, bits = park.rotationsOf(c); rotation < 4; rotation++)
            {
                oneSided.push_back(&chunks[size_t(c)][size_t(rotation + 4)]);
                if (bits >> rotation & 1)
                    visible.push_back(&chunks[size_t(c)][size_t(rotation)]);
            }
    }
    visible.push_back(&chunks.back()[0]);
    visible.push_back(&movers[mover]);

    glEnable(GL_DEPTH_TEST);
    glDepthFunc(GL_LEQUAL);
    glDisable(GL_CULL_FACE);
    glBindTexture(GL_TEXTURE_2D_ARRAY, atlas);
    glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, small ? GL_NEAREST_MIPMAP_NEAREST : GL_LINEAR_MIPMAP_LINEAR);
    drawnTriangles = 0;
    for (int p = 0; p < PASSES; p++)
    {
        glUseProgram(programs[p].id);
        glUniformMatrix4fv(programs[p].eyes, 2, GL_FALSE, eyes[0].m);
        glUniform4f(programs[p].viewer, head.x, head.y, park.eyeX, park.eyeY);
        glUniform1i(programs[p].least, small ? 2 : 1);
        if (p == PASS_TRANSPARENT)
        {
            glEnable(GL_BLEND);
            glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
            glDepthMask(GL_FALSE);
        }
        auto drawAll = [&] {
            for (auto* d : visible)
                d->draw(p);
            glEnable(GL_CULL_FACE);
            for (auto* d : oneSided)
                d->draw(p);
            glDisable(GL_CULL_FACE);
        };
        if (p == PASS_FAINT) // the nearest layer only, or a ride of many parts would add up to a solid one
        {
            glDepthMask(GL_TRUE);
            glColorMask(GL_FALSE, GL_FALSE, GL_FALSE, GL_FALSE);
            drawAll();
            glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);
        }
        drawAll();
    }
    glDepthMask(GL_TRUE);
    glDisable(GL_BLEND);
    glBindVertexArray(0);
}

#include "panels.h"
#include "menu.h"

// ---- The headset ----

static XrInstance instance;
static XrSystemId systemId;
static XrSession session;
static XrSpace room;
static XrSwapchain chain;
static std::vector<GLuint> targets;
static XrPassthroughLayerFB passthrough;
static bool running, hasRate, hasLevels, hasThreads;

static XrResult check(XrResult r, const char* what)
{
    if (XR_FAILED(r))
    {
        char why[XR_MAX_RESULT_STRING_SIZE] = "?";
        if (instance)
            xrResultToString(instance, r, why);
        printf("%s: %s (%d)\n", what, why, r);
        leave();
    }
    return r;
}
#define XR(call) check(call, #call)

template<typename F>
static F function(const char* name)
{
    F f = nullptr;
    XR(xrGetInstanceProcAddr(instance, name, reinterpret_cast<PFN_xrVoidFunction*>(&f)));
    return f;
}
#define FUNCTION(name) auto name = function<PFN_##name>(#name)

static void headsetStart()
{
    FUNCTION(xrInitializeLoaderKHR);
    XrLoaderInitInfoAndroidKHR loader{ XR_TYPE_LOADER_INIT_INFO_ANDROID_KHR, nullptr, app->activity->vm, app->activity->clazz };
    XR(xrInitializeLoaderKHR(reinterpret_cast<XrLoaderInitInfoBaseHeaderKHR*>(&loader)));

    uint32_t n = 0;
    XR(xrEnumerateInstanceExtensionProperties(nullptr, 0, &n, nullptr));
    std::vector<XrExtensionProperties> have(n, { XR_TYPE_EXTENSION_PROPERTIES });
    XR(xrEnumerateInstanceExtensionProperties(nullptr, n, &n, have.data()));
    std::vector<const char*> use{ XR_KHR_ANDROID_CREATE_INSTANCE_EXTENSION_NAME, XR_KHR_OPENGL_ES_ENABLE_EXTENSION_NAME, XR_FB_PASSTHROUGH_EXTENSION_NAME };
    auto wish = [&](const char* name, bool& got) {
        for (auto& e : have)
            if (!strcmp(e.extensionName, name))
                got = true;
        if (got)
            use.push_back(name);
    };
    wish(XR_FB_DISPLAY_REFRESH_RATE_EXTENSION_NAME, hasRate);
    wish(XR_EXT_PERFORMANCE_SETTINGS_EXTENSION_NAME, hasLevels);
    wish(XR_KHR_ANDROID_THREAD_SETTINGS_EXTENSION_NAME, hasThreads);

    XrInstanceCreateInfoAndroidKHR android{ XR_TYPE_INSTANCE_CREATE_INFO_ANDROID_KHR, nullptr, app->activity->vm, app->activity->clazz };
    XrInstanceCreateInfo i{ XR_TYPE_INSTANCE_CREATE_INFO, &android };
    strcpy(i.applicationInfo.applicationName, "Tabletop Park");
    i.applicationInfo.apiVersion = XR_API_VERSION_1_0;
    i.enabledExtensionCount = uint32_t(use.size());
    i.enabledExtensionNames = use.data();
    XR(xrCreateInstance(&i, &instance));
    XrSystemGetInfo s{ XR_TYPE_SYSTEM_GET_INFO, nullptr, XR_FORM_FACTOR_HEAD_MOUNTED_DISPLAY };
    XR(xrGetSystem(instance, &s, &systemId));
}

static GLuint makeTarget(GLuint picture)
{
    auto attach = reinterpret_cast<void (*)(GLenum, GLenum, GLuint, GLint, GLsizei, GLint, GLsizei)>(
        eglGetProcAddress("glFramebufferTextureMultisampleMultiviewOVR"));
    if (attach == nullptr)
        printf("no multiview drawing\n"), leave();
    static GLuint depth;
    if (!depth)
    {
        glGenTextures(1, &depth);
        glBindTexture(GL_TEXTURE_2D_ARRAY, depth);
        glTexStorage3D(GL_TEXTURE_2D_ARRAY, 1, GL_DEPTH_COMPONENT24, GLsizei(eyeWidth), GLsizei(eyeHeight), 2);
    }
    GLuint fbo;
    glGenFramebuffers(1, &fbo);
    glBindFramebuffer(GL_DRAW_FRAMEBUFFER, fbo);
    attach(GL_DRAW_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, picture, 0, 4, 0, 2);
    attach(GL_DRAW_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, depth, 0, 4, 0, 2);
    if (GLenum state = glCheckFramebufferStatus(GL_DRAW_FRAMEBUFFER); state != GL_FRAMEBUFFER_COMPLETE)
        printf("the drawing surface is not usable: 0x%x\n", state), leave();
    return fbo;
}

static void sessionStart()
{
    FUNCTION(xrGetOpenGLESGraphicsRequirementsKHR);
    XrGraphicsRequirementsOpenGLESKHR need{ XR_TYPE_GRAPHICS_REQUIREMENTS_OPENGL_ES_KHR };
    XR(xrGetOpenGLESGraphicsRequirementsKHR(instance, systemId, &need));
    XrGraphicsBindingOpenGLESAndroidKHR gl{ XR_TYPE_GRAPHICS_BINDING_OPENGL_ES_ANDROID_KHR, nullptr, display, config, context };
    XrSessionCreateInfo i{ XR_TYPE_SESSION_CREATE_INFO, &gl, 0, systemId };
    XR(xrCreateSession(instance, &i, &session));

    XrReferenceSpaceCreateInfo r{ XR_TYPE_REFERENCE_SPACE_CREATE_INFO, nullptr, XR_REFERENCE_SPACE_TYPE_STAGE, { { 0, 0, 0, 1 }, {} } };
    if (XR_FAILED(xrCreateReferenceSpace(session, &r, &room)))
    {
        r.referenceSpaceType = XR_REFERENCE_SPACE_TYPE_LOCAL;
        r.poseInReferenceSpace.position.y = -1.4f;
        XR(xrCreateReferenceSpace(session, &r, &room));
    }

    XrViewConfigurationView v[2] = { { XR_TYPE_VIEW_CONFIGURATION_VIEW }, { XR_TYPE_VIEW_CONFIGURATION_VIEW } };
    uint32_t n;
    XR(xrEnumerateViewConfigurationViews(instance, systemId, XR_VIEW_CONFIGURATION_TYPE_PRIMARY_STEREO, 2, &n, v));
    eyeWidth = uint32_t(float(v[0].recommendedImageRectWidth) * options.sharpness) & ~7u;
    eyeHeight = uint32_t(float(v[0].recommendedImageRectHeight) * options.sharpness) & ~7u;
    XrSwapchainCreateInfo c{ XR_TYPE_SWAPCHAIN_CREATE_INFO };
    c.usageFlags = XR_SWAPCHAIN_USAGE_COLOR_ATTACHMENT_BIT | XR_SWAPCHAIN_USAGE_SAMPLED_BIT;
    c.format = GL_SRGB8_ALPHA8;
    c.sampleCount = c.faceCount = c.mipCount = 1;
    c.width = eyeWidth, c.height = eyeHeight, c.arraySize = 2;
    XR(xrCreateSwapchain(session, &c, &chain));
    XR(xrEnumerateSwapchainImages(chain, 0, &n, nullptr));
    std::vector<XrSwapchainImageOpenGLESKHR> images(n, { XR_TYPE_SWAPCHAIN_IMAGE_OPENGL_ES_KHR });
    XR(xrEnumerateSwapchainImages(chain, n, &n, reinterpret_cast<XrSwapchainImageBaseHeader*>(images.data())));
    for (auto& image : images)
        targets.push_back(makeTarget(image.image));
    printf("each eye is %u by %u\n", eyeWidth, eyeHeight);

    FUNCTION(xrCreatePassthroughFB);
    FUNCTION(xrCreatePassthroughLayerFB);
    XrPassthroughFB p;
    XrPassthroughCreateInfoFB pi{ XR_TYPE_PASSTHROUGH_CREATE_INFO_FB, nullptr, XR_PASSTHROUGH_IS_RUNNING_AT_CREATION_BIT_FB };
    XR(xrCreatePassthroughFB(session, &pi, &p));
    XrPassthroughLayerCreateInfoFB l{ XR_TYPE_PASSTHROUGH_LAYER_CREATE_INFO_FB, nullptr, p, XR_PASSTHROUGH_IS_RUNNING_AT_CREATION_BIT_FB,
                                      XR_PASSTHROUGH_LAYER_PURPOSE_RECONSTRUCTION_FB };
    XR(xrCreatePassthroughLayerFB(session, &l, &passthrough));
}

static void sessionBegin()
{
    XrSessionBeginInfo b{ XR_TYPE_SESSION_BEGIN_INFO, nullptr, XR_VIEW_CONFIGURATION_TYPE_PRIMARY_STEREO };
    XR(xrBeginSession(session, &b));
    running = true;
    if (hasRate)
    {
        FUNCTION(xrRequestDisplayRefreshRateFB);
        if (XR_FAILED(xrRequestDisplayRefreshRateFB(session, options.rate)))
            printf("the headset refused %.0f pictures a second\n", options.rate);
    }
    if (hasLevels)
    {
        FUNCTION(xrPerfSettingsSetPerformanceLevelEXT);
        for (auto part : { XR_PERF_SETTINGS_DOMAIN_CPU_EXT, XR_PERF_SETTINGS_DOMAIN_GPU_EXT })
            xrPerfSettingsSetPerformanceLevelEXT(session, part, XR_PERF_SETTINGS_LEVEL_SUSTAINED_HIGH_EXT);
    }
    if (hasThreads)
    {
        FUNCTION(xrSetAndroidApplicationThreadKHR);
        xrSetAndroidApplicationThreadKHR(session, XR_ANDROID_THREAD_TYPE_RENDERER_MAIN_KHR, uint32_t(gettid()));
    }
}

static void headsetEvents()
{
    for (;;)
    {
        XrEventDataBuffer e{ XR_TYPE_EVENT_DATA_BUFFER };
        if (xrPollEvent(instance, &e) != XR_SUCCESS)
            return;
        if (e.type != XR_TYPE_EVENT_DATA_SESSION_STATE_CHANGED)
            continue;
        XrSessionState s = reinterpret_cast<XrEventDataSessionStateChanged*>(&e)->state;
        printf("session state %d\n", s);
        park.running = s == XR_SESSION_STATE_FOCUSED || s == XR_SESSION_STATE_VISIBLE;
        if (s == XR_SESSION_STATE_READY)
            sessionBegin();
        else if (s == XR_SESSION_STATE_STOPPING)
            running = false, XR(xrEndSession(session));
        else if (s == XR_SESSION_STATE_EXITING || s == XR_SESSION_STATE_LOSS_PENDING)
            leave();
    }
}

// ---- Hands: the laser first, then squeeze to carry the park, both to turn and resize it ----

enum
{
    GRIP,
    AIM,
    SQUEEZE,
    TRIGGER,
    STICK,
    LOWER, // X and A
    UPPER, // Y and B
    MENU,  // on the left hand only
    ACTIONS
};
static XrActionSet actionSet;
static XrAction actions[ACTIONS];
static XrPath handPath[2];
static XrSpace gripSpace[2], aimSpace[2];

static XrPath path(const char* text)
{
    XrPath p;
    XR(xrStringToPath(instance, text, &p));
    return p;
}

static void handsStart()
{
    static const struct
    {
        const char* name;
        XrActionType type;
        const char* at[2];
    } list[ACTIONS] = { { "grip", XR_ACTION_TYPE_POSE_INPUT, { "grip/pose", "grip/pose" } },
                        { "aim", XR_ACTION_TYPE_POSE_INPUT, { "aim/pose", "aim/pose" } },
                        { "squeeze", XR_ACTION_TYPE_FLOAT_INPUT, { "squeeze/value", "squeeze/value" } },
                        { "trigger", XR_ACTION_TYPE_FLOAT_INPUT, { "trigger/value", "trigger/value" } },
                        { "stick", XR_ACTION_TYPE_VECTOR2F_INPUT, { "thumbstick", "thumbstick" } },
                        { "lower", XR_ACTION_TYPE_BOOLEAN_INPUT, { "x/click", "a/click" } },
                        { "upper", XR_ACTION_TYPE_BOOLEAN_INPUT, { "y/click", "b/click" } },
                        { "menu", XR_ACTION_TYPE_BOOLEAN_INPUT, { "menu/click", nullptr } } };
    XrActionSetCreateInfo set{ XR_TYPE_ACTION_SET_CREATE_INFO, nullptr, "park", "Park" };
    XR(xrCreateActionSet(instance, &set, &actionSet));
    handPath[0] = path("/user/hand/left"), handPath[1] = path("/user/hand/right");
    std::vector<XrActionSuggestedBinding> bind;
    for (int a = 0; a < ACTIONS; a++)
    {
        XrActionCreateInfo i{ XR_TYPE_ACTION_CREATE_INFO };
        i.actionType = list[a].type, i.countSubactionPaths = 2, i.subactionPaths = handPath;
        strcpy(i.actionName, list[a].name), strcpy(i.localizedActionName, list[a].name);
        XR(xrCreateAction(actionSet, &i, &actions[a]));
        for (int h = 0; h < 2; h++)
            if (list[a].at[h])
                bind.push_back({ actions[a], path((std::string(h ? "/user/hand/right/input/" : "/user/hand/left/input/") + list[a].at[h]).c_str()) });
    }
    XrInteractionProfileSuggestedBinding s{ XR_TYPE_INTERACTION_PROFILE_SUGGESTED_BINDING, nullptr,
                                            path("/interaction_profiles/oculus/touch_controller"), uint32_t(bind.size()), bind.data() };
    XR(xrSuggestInteractionProfileBindings(instance, &s));
    XrSessionActionSetsAttachInfo at{ XR_TYPE_SESSION_ACTION_SETS_ATTACH_INFO, nullptr, 1, &actionSet };
    XR(xrAttachSessionActionSets(session, &at));
    for (int h = 0; h < 2; h++)
    {
        XrActionSpaceCreateInfo i{ XR_TYPE_ACTION_SPACE_CREATE_INFO, nullptr, actions[GRIP], handPath[h], { { 0, 0, 0, 1 }, {} } };
        XR(xrCreateActionSpace(session, &i, &gripSpace[h]));
        i.action = actions[AIM];
        XR(xrCreateActionSpace(session, &i, &aimSpace[h]));
    }
}

static void hands(XrTime when, float dt, const XrView& eye)
{
    XrActiveActionSet active{ actionSet, XR_NULL_PATH };
    XrActionsSyncInfo sync{ XR_TYPE_ACTIONS_SYNC_INFO, nullptr, 1, &active };
    if (xrSyncActions(session, &sync) != XR_SUCCESS)
        return;
    static bool held[2];
    static V3 last[2];
    static float lastYaw[2];
    V3 now[2]{};
    float yaw[2]{};
    bool steady[2]{};
    float grow = 0, spin = 0, lift = 0;
    V3 head = xyz(eye.pose.position), facing = turn(eye.pose.orientation, { 0, 0, -1 });
    auto amount = [](int action, int h) {
        XrActionStateGetInfo get{ XR_TYPE_ACTION_STATE_GET_INFO, nullptr, actions[action], handPath[h] };
        XrActionStateFloat state{ XR_TYPE_ACTION_STATE_FLOAT };
        XR(xrGetActionStateFloat(session, &get, &state));
        return state;
    };
    auto button = [](int action, int h, bool pressedNow) {
        XrActionStateGetInfo get{ XR_TYPE_ACTION_STATE_GET_INFO, nullptr, actions[action], handPath[h] };
        XrActionStateBoolean state{ XR_TYPE_ACTION_STATE_BOOLEAN };
        XR(xrGetActionStateBoolean(session, &get, &state));
        return state.isActive && state.currentState && (state.changedSinceLastSync || !pressedNow);
    };
    auto stickOf = [](int h) {
        XrActionStateGetInfo get{ XR_TYPE_ACTION_STATE_GET_INFO, nullptr, actions[STICK], handPath[h] };
        XrActionStateVector2f state{ XR_TYPE_ACTION_STATE_VECTOR2F };
        XR(xrGetActionStateVector2f(session, &get, &state));
        return state.isActive ? state.currentState : XrVector2f{};
    };
    static Hands in;
    for (int h = 0; h < 2; h++)
    {
        XrSpaceLocation where{ XR_TYPE_SPACE_LOCATION };
        XR(xrLocateSpace(aimSpace[h], room, when, &where));
        auto& hand = in.hand[h];
        hand.seen = (where.locationFlags & XR_SPACE_LOCATION_POSITION_VALID_BIT) && (where.locationFlags & XR_SPACE_LOCATION_ORIENTATION_VALID_BIT);
        hand.at = xyz(where.pose.position), hand.along = turn(where.pose.orientation, { 0, 0, -1 });
        hand.trigger = amount(TRIGGER, h).currentState > (hand.trigger ? .35f : .6f);
        hand.squeeze = amount(SQUEEZE, h).currentState > (hand.squeeze ? .3f : .6f);
        hand.stickY = stickOf(h).y;
    }
    in.again = button(LOWER, 0, true), in.rotate = button(LOWER, 1, true);
    in.swap = button(UPPER, 0, true), in.second = button(UPPER, 1, false);
    in.menu = button(MENU, 0, true);
    if (in.again)
        table.fit(), table.place(head, facing);
    useHands(in, head, facing, dt);

    for (int h = 0; h < 2; h++)
    {
        XrActionStateFloat squeeze = amount(SQUEEZE, h);
        XrSpaceLocation where{ XR_TYPE_SPACE_LOCATION };
        XR(xrLocateSpace(gripSpace[h], room, when, &where));
        bool seen = where.locationFlags & XR_SPACE_LOCATION_POSITION_VALID_BIT;
        now[h] = xyz(where.pose.position);
        V3 along = turn(where.pose.orientation, { 0, 0, -1 });
        yaw[h] = atan2f(-along.x, -along.z);
        bool hold = seen && !options.locked && !ui.busy[h] && squeeze.isActive && squeeze.currentState > (held[h] ? .3f : .6f);
        steady[h] = hold && held[h];
        held[h] = hold;

        auto past = [](float a) { return fabsf(a) < .25f ? 0 : a; };
        if (auto stick = stickOf(h); !ui.busy[h] && !options.locked)
            spin += past(stick.x), (h != int(options.zoomLeft) ? grow : lift) += past(stick.y);
    }
    auto about = [](V3 from, V3 to, float turnBy, float growBy) {
        float scale = std::min(std::max(table.scale * growBy, .002f / 32), .2f / 32);
        V3 off = yawed(table.at - from, turnBy);
        float by = scale / table.scale;
        table.at = to + V3{ off.x * by, off.y, off.z * by }; // the park stays on the table as it grows
        table.scale = scale, table.yaw += turnBy;
    };
    if (steady[0] && steady[1])
    {
        V3 a = last[1] - last[0], b = now[1] - now[0];
        a.y = b.y = 0;
        about((last[0] + last[1]) * .5f, (now[0] + now[1]) * .5f, atan2f(b.x, b.z) - atan2f(a.x, a.z), sqrtf(dot(b, b) / std::max(dot(a, a), 1e-4f)));
    }
    else
        for (int h = 0; h < 2; h++)
            if (steady[h])
                about(last[h], now[h], remainderf(yaw[h] - lastYaw[h], 2 * float(M_PI)), 1);
    V3 pin = ui.dot && options.aboutLaser ? ui.beamTo : table.at;
    about(pin, pin + V3{ 0, lift * dt * .4f, 0 }, spin * dt * 1.2f * (options.reversed ? -options.turn : options.turn), expf(grow * dt * options.zoom));
    for (int h = 0; h < 2; h++)
        last[h] = now[h], lastYaw[h] = yaw[h];
}

static void frame()
{
    XrFrameState fs{ XR_TYPE_FRAME_STATE };
    XR(xrWaitFrame(session, nullptr, &fs));
    XR(xrBeginFrame(session, nullptr));
    double from = seconds();
    static double before = from, told = from, busy, worst;
    static int frames;
    float dt = float(std::min(from - before, .1));
    before = from;

    XrViewLocateInfo li{ XR_TYPE_VIEW_LOCATE_INFO, nullptr, XR_VIEW_CONFIGURATION_TYPE_PRIMARY_STEREO, fs.predictedDisplayTime, room };
    XrViewState vs{ XR_TYPE_VIEW_STATE };
    XrView v[2] = { { XR_TYPE_VIEW }, { XR_TYPE_VIEW } };
    uint32_t n;
    XR(xrLocateViews(session, &li, &vs, 2, &n, v));
    bool located = (vs.viewStateFlags & XR_VIEW_STATE_ORIENTATION_VALID_BIT) && (vs.viewStateFlags & XR_VIEW_STATE_POSITION_VALID_BIT);
    static bool placed;
    if (located && !placed)
        placed = true, table.place(xyz(v[0].pose.position), turn(v[0].pose.orientation, { 0, 0, -1 }));
    if (located)
        hands(fs.predictedDisplayTime, dt, v[0]);

    takeUpdates(park.ready ? .003 : .008);

    XrCompositionLayerPassthroughFB behind{ XR_TYPE_COMPOSITION_LAYER_PASSTHROUGH_FB, nullptr, XR_COMPOSITION_LAYER_BLEND_TEXTURE_SOURCE_ALPHA_BIT,
                                            XR_NULL_HANDLE, passthrough };
    XrCompositionLayerProjectionView pv[2];
    XrCompositionLayerProjection front{ XR_TYPE_COMPOSITION_LAYER_PROJECTION, nullptr, XR_COMPOSITION_LAYER_BLEND_TEXTURE_SOURCE_ALPHA_BIT, room, 2, pv };
    const XrCompositionLayerBaseHeader* layers[2] = { reinterpret_cast<XrCompositionLayerBaseHeader*>(&behind),
                                                      reinterpret_cast<XrCompositionLayerBaseHeader*>(&front) };
    uint32_t count = 0;
    if (fs.shouldRender)
    {
        count = 1;
        if (located)
        {
            uint32_t k;
            XR(xrAcquireSwapchainImage(chain, nullptr, &k));
            XrSwapchainImageWaitInfo w{ XR_TYPE_SWAPCHAIN_IMAGE_WAIT_INFO, nullptr, XR_INFINITE_DURATION };
            XR(xrWaitSwapchainImage(chain, &w));
            drawView(v, targets[k]);
            const GLenum unwanted = GL_DEPTH_ATTACHMENT;
            glInvalidateFramebuffer(GL_DRAW_FRAMEBUFFER, 1, &unwanted);
            glFlush();
            XR(xrReleaseSwapchainImage(chain, nullptr));
            for (uint32_t e = 0; e < 2; e++)
                pv[e] = { XR_TYPE_COMPOSITION_LAYER_PROJECTION_VIEW, nullptr, v[e].pose, v[e].fov,
                          { chain, { { 0, 0 }, { int32_t(eyeWidth), int32_t(eyeHeight) } }, e } };
            count = 2;
        }
    }
    XrFrameEndInfo end{ XR_TYPE_FRAME_END_INFO, nullptr, fs.predictedDisplayTime, XR_ENVIRONMENT_BLEND_MODE_OPAQUE, count, layers };
    XR(xrEndFrame(session, &end));

    double now = seconds();
    busy += now - from, worst = std::max(worst, now - from), frames++;
    if (now - told > 5)
    {
        auto t = park.timing();
        printf("%.1f pictures a second, %.2f ms work each, worst %.2f, %d triangles | game: %d ticks, %d late, tick %.2f, windows %.2f, moving %.2f, fixed %.2f ms, "
               "%d chunks sent, %d pages, %d sprites, %d restarts, %d sound gaps, loudest %d%%\n",
               frames / (now - told), busy / frames * 1000, worst * 1000, drawnTriangles, t.ticks, t.late, t.tick, t.game, t.moving, t.fixed, t.chunksSent, t.layers,
               t.pictures, t.restarts, soundGaps(), soundLoudest());
        if (GLenum bad = glGetError())
            printf("graphics error 0x%x\n", bad);
        if (auto why = park.problem(); !why.empty())
            printf("the park stopped: %s\n", why.c_str());
        told = now, busy = worst = 0, frames = 0;
    }
}

void android_main(android_app* a)
{
    app = a;
    std::string files = a->activity->externalDataPath;
    if (freopen((files + "/log.txt").c_str(), "w", stdout))
        dup2(fileno(stdout), fileno(stderr)), setvbuf(stdout, nullptr, _IOLBF, 0);
    settingsFile = files + "/settings.txt";
    readOptions(files + "/options.txt");
    readOptions(settingsFile);
    graphicsStart();
    headsetStart();
    sessionStart();
    handsStart();
    park.start(files + "/home", files + "/home/rct2/Scenarios/" + options.park, options.region, options.resume);
    table.fit();
    drawingStart();
    panelsStart();
    while (!a->destroyRequested)
    {
        android_poll_source* s;
        while (ALooper_pollOnce(running ? 0 : 50, nullptr, nullptr, reinterpret_cast<void**>(&s)) >= 0)
            if (s)
                s->process(a, s);
        headsetEvents();
        if (running)
            frame();
    }
    leave();
}
