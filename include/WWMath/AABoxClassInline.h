// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#ifndef BFME2_AABOXCLASSINLINE_H
#define BFME2_AABOXCLASSINLINE_H

#include "WWMath/AABoxClass.h"

inline void AABoxClass::Init(const MinMaxAABoxClass &minmaxbox)
{
	Center = (minmaxbox.MaxCorner + minmaxbox.MinCorner) * 0.5f;
	Extent = (minmaxbox.MaxCorner - minmaxbox.MinCorner) * 0.5f;
}

#endif
