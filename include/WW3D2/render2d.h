#pragma once
#include "WWMath/RectClass.h"

// Render2DClass: the 2D quad batcher the display draws through. Only the members callers use are declared; its
// fields are owned by render2d.cpp.
class Render2DClass {
public:
	void Set_Coordinate_Range(const RectClass &range);
};
