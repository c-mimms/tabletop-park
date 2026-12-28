// The menu of our own layer: windows, and how the park is moved. Included by app.cpp.
#pragma once

static std::string settingsFile;

static void saveSettings()
{
    if (settingsFile.empty())
        return;
    std::ofstream out(settingsFile);
    out << "panel_mm=" << options.pixel * 1000 << "\nzoom_speed=" << options.zoom << "\nturn_speed=" << options.turn << "\nturn_reversed=" << options.reversed
        << "\nzoom_left=" << options.zoomLeft << "\nabout_laser=" << options.aboutLaser << "\nlocked=" << options.locked << "\npinned=" << options.pinned << "\nride_light=" << int(gRigLook)
        << "\npixel_look=" << options.pixelLook << "\n";
}

struct MenuLine
{
    MenuRow row;
    std::function<void(int)> use; // -1 or 1
};

static std::vector<MenuLine> menuLines()
{
    auto percent = [](float v) { return std::to_string(int(lroundf(v * 100))) + "%"; };
    auto speed = [](float& v) { return [&v](int step) { v = std::clamp(v + float(step) * .25f, 0.f, 3.f); }; };
    auto flip = [](bool& v) { return [&v](int) { v = !v; }; };
    float tile = table.scale * 32000;
    char size[24];
    snprintf(size, sizeof size, "%.1f mm", tile);
    return {
        { { "Close all windows", "" }, [](int) { park.closeWindows = true; } },
        { { ui.hidden.empty() ? "Hide all windows" : "Show the hidden windows", "" }, [](int) { hideWindows(ui.hidden.empty()); } },
        { { "Tidy windows into their places", "" }, [](int) { setOutAgain(); } },
        { { "Windows start", ui.onTable ? "on table" : "floating" }, [](int) { ui.onTable = !ui.onTable, setOutAgain(); } },
        { { "Moved windows", options.pinned ? "stay put" : "follow me" }, flip(options.pinned) },
        { { "Window size", percent(options.pixel / .0012f) }, [](int step) { options.pixel = std::clamp(options.pixel + float(step) * .00012f, .0006f, .003f); } },
        { { "Size of a tile", size }, [](int step) { table.scale = std::clamp(table.scale * (step > 0 ? 1.15f : 1 / 1.15f), .002f / 32, .2f / 32); } },
        { { "Turn the park", "15 deg" }, [](int step) { table.yaw += float(step) * float(M_PI) / 12; } },
        { { "Park height", std::to_string(int(lroundf(table.at.y * 100))) + " cm" }, [](int step) { table.at.y += float(step) * .02f; } },
        { { "Hold park still", options.locked ? "yes" : "no" }, flip(options.locked) },
        { { "Stick zoom speed", percent(options.zoom) }, speed(options.zoom) },
        { { "Stick turn speed", percent(options.turn) }, speed(options.turn) },
        { { "Stick turn direction", options.reversed ? "reversed" : "normal" }, flip(options.reversed) },
        { { "Zoom with", options.zoomLeft ? "left stick" : "right stick" }, flip(options.zoomLeft) },
        { { "Zoom and turn about", options.aboutLaser ? "laser" : "middle" }, flip(options.aboutLaser) },
        { { "Coarse pixels", kPixelLooks[options.pixelLook] },
          [](int step) { options.pixelLook = (options.pixelLook + step + kPixelLookCount) % kPixelLookCount; } },
        { { "Ride light", gRigLook == RigLook::lit ? "real" : gRigLook == RigLook::drawn ? "painted" : "old model" },
          [](int step) { gRigLook = RigLook((int(gRigLook) + step + 3) % 3); } },
    };
}

static void showMenu(bool open)
{
    static std::vector<MenuRow> sent;
    std::vector<MenuRow> rows;
    if (open)
        for (auto& line : menuLines())
            rows.push_back(line.row);
    if (rows != sent)
        park.showMenu(rows), sent = std::move(rows);
}

static void useMenu(float x, float y)
{
    auto lines = menuLines();
    int row = int((y - MenuRow::kTitle) / MenuRow::kHeight);
    if (y < MenuRow::kTitle || row >= int(lines.size()))
        return;
    int step = x >= MenuRow::kMore ? 1 : -1;
    if (!lines[size_t(row)].row.value.empty() && x < MenuRow::kLess)
        return;
    lines[size_t(row)].use(step);
    saveSettings();
}
