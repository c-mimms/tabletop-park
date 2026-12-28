#pragma once
#include "ui.h"

struct Block // tiles, the end not included
{
    int x0, y0, x1, y1;
};

ParkHit pickPark(const Pointer& pointer, Block block, const std::function<int(int, int)>& rotationOf, Reach reach);
