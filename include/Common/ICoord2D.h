#pragma once
#include <stddef.h>
// SIZE 0x8, no base or virtual functions. Retail buildRegion 0x0030F8A2,
// appendPixelArgument 0x0030F9D8 and text transfer 0x0060DB58 read two ints.
struct ICoord2D
{
    int x; // 0x0
    int y; // 0x4

    ICoord2D &operator*=(int scale);
    ICoord2D &operator/=(int divisor);
    ICoord2D &MoveBy(int dx);
};
typedef char ICoord2DSize[(sizeof(ICoord2D) == 8) ? 1 : -1];
typedef char ICoord2DYOffset[(offsetof(ICoord2D,y) == 4) ? 1 : -1];
