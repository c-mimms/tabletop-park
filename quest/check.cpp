// Runs the app's park and drawing on the headset's graphics chip without the headset: a pretend head circles the table.
// check HOME PARK OUT_FOLDER SECONDS [option=value ...]
// It also writes OUT_FOLDER/sound.wav.
// check HOME PARK OUT_FOLDER STEPS_FILE [option=value ...] works the windows with a pretend hand instead.
#include "app.cpp"

#include <sstream>

static void look(XrView& v, V3 at, V3 target, float side)
{
    V3 z = at - target;
    z = z * (1 / sqrtf(dot(z, z)));
    V3 x = cross({ 0, 1, 0 }, z);
    x = x * (1 / sqrtf(dot(x, x)));
    V3 y = cross(z, x);
    float w = sqrtf(std::max(0.f, 1 + x.x + y.y + z.z)) / 2;
    XrQuaternionf q{ 0, 1, 0, 0 };
    if (w > .01f)
        q = { (y.z - z.y) / (4 * w), (z.x - x.z) / (4 * w), (x.y - y.x) / (4 * w), w };
    V3 p = at + x * side;
    v = { XR_TYPE_VIEW, nullptr, { q, { p.x, p.y, p.z } }, { side < 0 ? -.94f : -.7f, side < 0 ? .7f : .94f, .77f, -.96f } };
}

static void save(const std::string& name, GLuint picture)
{
    GLuint fbo;
    glGenFramebuffers(1, &fbo);
    glBindFramebuffer(GL_READ_FRAMEBUFFER, fbo);
    glFramebufferTextureLayer(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, picture, 0, 0);
    std::vector<uint8_t> p(size_t(eyeWidth) * eyeHeight * 4);
    glReadPixels(0, 0, GLsizei(eyeWidth), GLsizei(eyeHeight), GL_RGBA, GL_UNSIGNED_BYTE, p.data());
    glDeleteFramebuffers(1, &fbo);
    FILE* f = fopen(name.c_str(), "wb");
    fprintf(f, "P6 %u %u 255\n", eyeWidth, eyeHeight);
    for (int y = int(eyeHeight) - 1; y >= 0; y--)
        for (uint32_t x = 0; x < eyeWidth; x++)
        {
            uint8_t* c = &p[(size_t(y) * eyeWidth + x) * 4];
            uint8_t out[3];
            for (int k = 0; k < 3; k++)
                out[k] = uint8_t(std::min(255, c[k] + 150 * (255 - c[3]) / 255));
            fwrite(out, 1, 3, f);
        }
    fclose(f);
}

// Steps, one to a line. KIND is the game's window class, or -1 for the keyboard; places are game pixels, tiles or metres.
//   click KIND X Y | park TILE_X TILE_Y Z | aim TILE_X TILE_Y Z | right TILE_X TILE_Y Z | drag TILE_X TILE_Y Z | up | scroll KIND X Y NOTCHES
//   carry KIND X Y Z (to a place in the room) | turn | swap | again | head X Y Z | look TILE_X TILE_Y Z | size MM | watch KIND | doze | run FRAMES | save
static void playSteps(const std::string& steps, const std::string& out, GLuint fbo, GLuint picture)
{
    V3 head{ 0, 1.5f, 0 }, target = table.at;
    Hands in;
    in.hand[1].seen = true;
    V3 aim = target;
    int saved = 0;
    auto run = [&](int frames) {
        for (int i = 0; i < frames; i++)
        {
            double from = seconds();
            auto& hand = in.hand[1];
            V3 facing = unit(target - head), right = unit(cross(facing, { 0, 1, 0 }));
            hand.at = head + right * .2f + facing * .2f + V3{ 0, -.3f, 0 }, hand.along = unit(aim - hand.at);
            useHands(in, head, facing, 1 / 72.f);
            in.menu = in.swap = in.again = in.rotate = false, hand.stickY = 0;
            takeUpdates(.003);
            XrView v[2];
            look(v[0], head, target, -.032f), look(v[1], head, target, .032f);
            drawView(v, fbo);
            glFlush();
            if (double wait = from + 1 / 72. - seconds(); wait > 0)
                usleep(useconds_t(wait * 1e6));
        }
    };
    auto tile = [](float x, float y, float z) { return table.toRoom({ x * 32 + 16, y * 32 + 16, z }); };
    auto over = [&](int kind, float x, float y) {
        for (auto& s : ui.sheets)
            if (s.panel.kind == kind || (kind < 0 && s.panel.role == Panel::keyboard))
            {
                aim = s.middle + s.right * ((x + .5f - float(s.panel.width) / 2) * options.pixel)
                    - s.up * ((y + .5f - float(s.panel.height) / 2) * options.pixel);
                return true;
            }
        printf("no window %d\n", kind);
        return false;
    };
    auto press = [&](bool& button) { run(6), button = true, run(8), button = false, run(8); };
    run(30);
    std::ifstream file(steps);
    for (std::string line; std::getline(file, line);)
    {
        std::istringstream words(line);
        std::string word;
        float x = 0, y = 0, z = 0, more = 0;
        words >> word;
        auto& hand = in.hand[1];
        if (word == "click" || word == "scroll" || word == "carry")
        {
            int kind;
            words >> kind >> x >> y >> z;
            if (word == "carry")
            {
                if (over(kind, 60, 6))
                    run(6), hand.trigger = true, run(4);
                aim = hand.at + unit(V3{ x, y, z } - hand.at) * ui.holdDistance;
                run(10), hand.trigger = false, run(8);
            }
            else if (over(kind, x, y) && word == "click")
                press(hand.trigger);
            else
                for (run(4); fabsf(z) > 0; z -= z > 0 ? 1 : -1)
                    hand.stickY = z > 0 ? 1 : -1, run(9);
        }
        else if (word == "park" || word == "aim" || word == "right" || word == "drag")
        {
            words >> x >> y >> z;
            aim = tile(x, y, z);
            run(4);
            if (word == "drag")
                hand.trigger = true, run(6);
            else if (word != "aim")
                press(word == "park" ? hand.trigger : in.second);
        }
        else if (word == "up")
            hand.trigger = false, run(8);
        else if (word == "turn" || word == "swap" || word == "again" || word == "menu")
            (word == "turn" ? in.rotate : word == "swap" ? in.swap : word == "menu" ? in.menu : in.again) = true, run(10);
        else if (word == "size") // millimetres to a tile
            words >> x, table.scale = x / 32000, run(80);
        else if (word == "head")
            words >> head.x >> head.y >> head.z, run(80);
        else if (word == "look")
            words >> x >> y >> z >> more, target = tile(x, y, z), run(10);
        else if (word == "watch")
        {
            int kind;
            words >> kind;
            V3 before = aim;
            if (over(kind, 100, 100))
                target = aim;
            aim = before, run(4);
        }
        else if (word == "doze") // as when the headset comes off
            park.running = false, usleep(1500000), park.running = true;
        else if (word == "run")
            words >> x, run(int(x));
        else if (word == "save")
        {
            save(out + "/step" + std::to_string(saved++) + ".ppm", picture);
            printf("picture %d: park corner %d %d, middle at %.2f %.2f, pointing %.2f\n", saved, park.where().x, park.where().y, table.at.x, table.at.z,
                   float(park.hitDistance));
            for (auto& s : ui.sheets)
                printf("  window %d at %.2f %.2f %.2f, %d by %d, slot %d, table %d\n", s.panel.kind, s.middle.x, s.middle.y, s.middle.z, s.panel.width,
                       s.panel.height, s.slot, s.onTable);
        }
    }
    auto t = park.timing();
    printf("%d ticks, %d late, tick %.2f, windows %.2f, moving %.2f, fixed %.2f, slowest %.1f ms, %d layers, %d pictures, graphics error 0x%x %s\n", t.ticks, t.late, t.tick,
           t.game, t.moving, t.fixed, t.slowest, t.layers, t.pictures, glGetError(), park.problem().c_str());
}

int main(int n, char** a)
{
    std::string out = a[3];
    double length = atof(a[4]);
    {
        std::ofstream file(out + "/check-options.txt");
        for (int i = 5; i < n; i++)
            file << a[i] << "\n";
    }
    options.resume = false;
    soundToSpeakers = false; // a sleeping headset takes nothing from them
    readOptions(out + "/check-options.txt");
    graphicsStart();
    eyeWidth = 1680, eyeHeight = 1760;
    GLuint picture;
    glGenTextures(1, &picture);
    glBindTexture(GL_TEXTURE_2D_ARRAY, picture);
    glTexStorage3D(GL_TEXTURE_2D_ARRAY, 1, GL_SRGB8_ALPHA8, GLsizei(eyeWidth), GLsizei(eyeHeight), 2);
    GLuint fbo = makeTarget(picture);
    park.start(a[1], a[2], options.region, options.resume);
    drawingStart();
    panelsStart();
    double start = seconds();
    while (!park.ready && park.problem().empty())
        takeUpdates(.01);
    while (seconds() - start < 6 && park.problem().empty())
    {
        double t = seconds();
        takeUpdates(.01);
        if (seconds() - t < .009 && park.ready)
            break;
    }
    printf("%s ready after %.2f s, lowest land %.0f\n", park.problem().c_str(), seconds() - start, float(park.ground));
    park.running = true;

    table.fit();
    float reach = park.where().size * table.scale * 32;
    table.place({ 0, 1.5f, reach * .6f + .45f }, { 0, 0, -1 });
    if (length <= 0)
    {
        table.place({ 0, 1.5f, 0 }, { 0, 0, -1 });
        playSteps(a[4], out, fbo, picture);
        fflush(stdout);
        _exit(0);
    }
    using GenQueries = void (*)(GLsizei, GLuint*);
    using GetQuery = void (*)(GLuint, GLenum, GLuint64*);
    auto getQuery = reinterpret_cast<GetQuery>(eglGetProcAddress("glGetQueryObjectui64vEXT"));
    constexpr GLenum kElapsed = 0x88BF;
    GLuint queries[4];
    glGenQueries(4, queries);

    std::vector<double> chip, work;
    std::vector<int16_t> heard;
    int saved = 0, frames = 0;
    start = seconds();
    park.timing();
    double next = start, triangles = 0;
    while (seconds() - start < length)
    {
        double now = seconds() - start, turnBy = now / length * 2 * M_PI;
        bool close = int(now) % 4 >= 2;
        float away = close ? reach * .3f + .15f : reach * .6f + .45f, high = close ? .4f : .75f;
        V3 middle = table.at + V3{ 0, .05f, 0 };
        V3 at = middle + V3{ float(sin(turnBy)) * away, high, float(cos(turnBy)) * away };
        XrView v[2];
        look(v[0], at, middle, -.032f), look(v[1], at, middle, .032f);
        if (size_t due = size_t(now * kSoundRate) * 2; due > heard.size())
        {
            size_t had = heard.size();
            heard.resize(due);
            soundMix(heard.data() + had, int(due - had) / 2);
        }
        double from = seconds();
        takeUpdates(.003);
        if (frames >= 4)
        {
            GLuint64 ns = 0;
            getQuery(queries[frames % 4], GL_QUERY_RESULT, &ns);
            chip.push_back(double(ns) / 1e6);
        }
        glBeginQuery(kElapsed, queries[frames % 4]);
        drawView(v, fbo);
        const GLenum unwanted = GL_DEPTH_ATTACHMENT;
        glInvalidateFramebuffer(GL_DRAW_FRAMEBUFFER, 1, &unwanted);
        glEndQuery(kElapsed);
        glFlush();
        work.push_back((seconds() - from) * 1000);
        triangles += drawnTriangles;
        frames++;
        if (now > (saved + .5) * length / 8 && saved < 8)
            save(out + "/check" + std::to_string(saved++) + ".ppm", picture), next = seconds();
        next += 1 / double(options.rate);
        if (double wait = next - seconds(); wait > 0)
            usleep(useconds_t(wait * 1e6));
    }
    soundSave(out + "/sound.wav", heard);
    auto line = [](const char* name, std::vector<double>& t) {
        std::sort(t.begin(), t.end());
        double sum = 0;
        for (double x : t)
            sum += x;
        printf("%s: mean %.2f, median %.2f, 95%% under %.2f, worst %.2f ms\n", name, sum / double(t.size()), t[t.size() / 2], t[t.size() * 95 / 100], t.back());
    };
    line("graphics chip", chip), line("drawing thread", work);
    auto t = park.timing();
    printf("heard from tile %.0f, %.0f, %.0f units away\n", park.earX / 32, park.earY / 32, float(park.earDistance));
    printf("%.1f pictures a second, %.0f triangles | game: %d ticks, %d late, tick %.2f, windows %.2f, moving %.2f, fixed %.2f ms, %d chunks sent, %d pages, %d sprites, %d restarts, loudest %d%%\n",
           frames / (seconds() - start), triangles / frames, t.ticks, t.late, t.tick, t.game, t.moving, t.fixed, t.chunksSent, t.layers, t.pictures, t.restarts, soundLoudest());
    printf("graphics error 0x%x\n", glGetError());
    fflush(stdout);
    _exit(0);
}
