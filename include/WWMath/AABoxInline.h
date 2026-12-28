// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// MinMaxAABoxClass::Init(const AABoxClass &) and Transform, both WWINLINE in Zero Hour's aabox.h.
// They live apart from AABoxClass.h because src/unk/O0019AFC0.cpp defines the out-of-line Init; a file includes this
// header where retail expands them in place.
#pragma once
#ifndef BFME2_AABOXINLINE_H
#define BFME2_AABOXINLINE_H

#include "WWMath/AABoxClass.h"

inline void MinMaxAABoxClass::Init(const AABoxClass &box)
{
	MinCorner = box.Center - box.Extent;
	MaxCorner = box.Center + box.Extent;
}

inline void MinMaxAABoxClass::Transform(const Matrix3D &tm)
{
	Vector3 oldmin = MinCorner;
	Vector3 oldmax = MaxCorner;
	tm.Transform_Min_Max_AABox(oldmin, oldmax, &MinCorner, &MaxCorner);
}

#endif
