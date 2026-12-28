// The park in coarse pixels: drawn into a small picture without smoothing, then enlarged with hard edges. The windows
// are drawn afterwards at full size. The size of a coarse pixel belongs to the park, so it grows and shrinks with it.
// Included by app.cpp.
#pragma once

static const char* const kPixelLooks[] = { "off", "fine", "medium", "coarse", "very coarse" };
constexpr int kPixelLookCount = 5;

static const char* enlargeVertexCode = R"(#version 320 es
#extension GL_OVR_multiview2 : require
layout(num_views = 2) in;
void main() {
    gl_Position = vec4(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0, 0.0, 1.0);
})";

static const char* enlargeFragmentCode = R"(#version 320 es
#extension GL_OVR_multiview2 : require
precision highp float;
precision highp int;
uniform highp sampler2DArray small;
uniform highp sampler2DArray far;
uniform highp vec2 count;
uniform highp vec2 full;
uniform highp vec2 shift[2];
out vec4 colour;
void main() {
    int eye = int(gl_ViewID_OVR);
    ivec2 at = clamp(ivec2(floor(gl_FragCoord.xy * count / full + shift[eye])), ivec2(0), ivec2(count) - 1);
    colour = texelFetch(small, ivec3(at, eye), 0);
    if (colour.a == 0.0) discard;
    gl_FragDepth = texelFetch(far, ivec3(at, eye), 0).r;
})";

static struct CoarsePark
{
    GLuint program = 0, fbo = 0, colour = 0, depth = 0, nothing = 0;
    GLint countAt = 0, fullAt = 0, shiftAt = 0;
    float room = 0; // the smallest pixel that the picture has room for
    GLsizei width = 0, height = 0;
    float shift[2][2] = {};

    // The size of a pixel in the headset's own, where the middle of the park is.
    float wanted(const XrView v[2]) const
    {
        constexpr float gamePixels[] = { 0, 1, 2, 4, 8 };
        V3 to = table.toRoom(table.middle()) - (xyz(v[0].pose.position) + xyz(v[1].pose.position)) * .5f;
        float dots = float(eyeWidth) / (tanf(v[0].fov.angleRight) - tanf(v[0].fov.angleLeft));
        float gamePixel = table.scale * sqrtf(.5f) / std::max(sqrtf(dot(to, to)), .1f) * dots;
        return std::clamp(gamePixels[options.pixelLook] * gamePixel, 1.f, 64.f);
    }

    void fit(float pixel)
    {
        if (!room || pixel < room || pixel > room * 2.5f)
            resize(exp2f(floorf(log2f(pixel))));
        width = GLsizei(lroundf(float(eyeWidth) / pixel)), height = GLsizei(lroundf(float(eyeHeight) / pixel));
    }

    void resize(float pixel)
    {
        room = pixel;
        GLsizei across = GLsizei(ceilf(float(eyeWidth) / room)), down = GLsizei(ceilf(float(eyeHeight) / room));
        if (!nothing)
            glGenVertexArrays(1, &nothing);
        glDeleteFramebuffers(1, &fbo), glDeleteTextures(1, &colour), glDeleteTextures(1, &depth);
        for (auto [name, format] : { std::pair{ &colour, GL_SRGB8_ALPHA8 }, { &depth, GL_DEPTH_COMPONENT24 } })
        {
            glGenTextures(1, name);
            glBindTexture(GL_TEXTURE_2D_ARRAY, *name);
            glTexStorage3D(GL_TEXTURE_2D_ARRAY, 1, GLenum(format), across, down, 2);
            glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
            glTexParameteri(GL_TEXTURE_2D_ARRAY, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
        }
        auto attach = reinterpret_cast<void (*)(GLenum, GLenum, GLuint, GLint, GLint, GLsizei)>(eglGetProcAddress("glFramebufferTextureMultiviewOVR"));
        glGenFramebuffers(1, &fbo);
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER, fbo);
        attach(GL_DRAW_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, colour, 0, 0, 2);
        attach(GL_DRAW_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, depth, 0, 0, 2);
        if (GLenum state = glCheckFramebufferStatus(GL_DRAW_FRAMEBUFFER); state != GL_FRAMEBUFFER_COMPLETE)
            printf("the small picture is not usable: 0x%x\n", state), leave();
    }

    void start()
    {
        program = glCreateProgram();
        glAttachShader(program, compile(GL_VERTEX_SHADER, enlargeVertexCode, 0));
        glAttachShader(program, compile(GL_FRAGMENT_SHADER, enlargeFragmentCode, 0));
        glLinkProgram(program);
        GLint good;
        glGetProgramiv(program, GL_LINK_STATUS, &good);
        if (!good)
            printf("the enlarging shaders did not link\n"), leave();
        countAt = glGetUniformLocation(program, "count"), fullAt = glGetUniformLocation(program, "full"), shiftAt = glGetUniformLocation(program, "shift");
        glUseProgram(program);
        glUniform1i(glGetUniformLocation(program, "small"), 0);
        glUniform1i(glGetUniformLocation(program, "far"), 1);
    }

    // The middle of the park always falls on the middle of a pixel, so the pixels keep their place when the head turns.
    void hold(M4 eyes[2])
    {
        V3 m = table.middle();
        for (int e = 0; e < 2; e++)
        {
            float* a = eyes[e].m;
            float w = a[3] * m.x + a[7] * m.y + a[11] * m.z + a[15];
            for (int k = 0; k < 2; k++)
            {
                float count = float(k ? height : width);
                shift[e][k] = 0;
                if (w <= .01f)
                    continue;
                float at = ((a[k] * m.x + a[4 + k] * m.y + a[8 + k] * m.z + a[12 + k]) / w * .5f + .5f) * count;
                shift[e][k] = floorf(at) + .5f - at;
                for (int c = 0; c < 4; c++)
                    a[c * 4 + k] += 2 * shift[e][k] / count * a[c * 4 + 3];
            }
        }
    }

    void enlarge() const
    {
        glUseProgram(program);
        glUniform2f(countAt, float(width), float(height));
        glUniform2f(fullAt, float(eyeWidth), float(eyeHeight));
        glUniform2fv(shiftAt, 2, shift[0]);
        glActiveTexture(GL_TEXTURE1);
        glBindTexture(GL_TEXTURE_2D_ARRAY, depth);
        glActiveTexture(GL_TEXTURE0);
        glBindTexture(GL_TEXTURE_2D_ARRAY, colour);
        glEnable(GL_DEPTH_TEST);
        glDepthFunc(GL_ALWAYS);
        glDisable(GL_CULL_FACE);
        glBindVertexArray(nothing);
        glDrawArrays(GL_TRIANGLES, 0, 3);
        glBindVertexArray(0);
        glDepthFunc(GL_LEQUAL);
    }
} coarse;

static void drawView(const XrView v[2], GLuint target)
{
    auto begin = [](GLuint fbo, GLsizei width, GLsizei height) {
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER, fbo);
        glViewport(0, 0, width, height);
        glClearColor(0, 0, 0, 0);
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
    };
    if (options.pixelLook)
    {
        coarse.fit(coarse.wanted(v));
        begin(coarse.fbo, coarse.width, coarse.height);
        drawPark(v, true);
    }
    begin(target, GLsizei(eyeWidth), GLsizei(eyeHeight));
    options.pixelLook ? coarse.enlarge() : drawPark(v, false);
    drawPanels(v);
}
