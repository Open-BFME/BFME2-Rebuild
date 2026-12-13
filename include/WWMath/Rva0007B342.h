// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Rva0007B342.h: the two-float point whose component-wise minimum and maximum
// updates retail emits out of line (the map's placeholder name). Both bodies read
// and write floats at +0 and +4, the Vector2 layout, and follow Zero Hour's
// Update_Min / Update_Max.
#pragma once
#ifndef BFME2_RVA0007B342_H
#define BFME2_RVA0007B342_H

#include "WWMath/Vector2.h"

class Rva0007B342 : public Vector2
{
public:
	void rva0007B342(const Rva0007B342 &a);
	void rva0007B367(const Rva0007B342 &a);
};

#endif
