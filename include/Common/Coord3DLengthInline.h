// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Coord3DLengthInline.h: Zero Hour's inline body of Coord3D::length.
// Coord3D.h only declares the function; the out-of-line copy is in src/unk/G000034FA.cpp.
#pragma once
#ifndef BFME2_COORD3DLENGTHINLINE_H
#define BFME2_COORD3DLENGTHINLINE_H

#include <math.h>
#include "Common/Coord3D.h"

inline Real Coord3D::length() const
{
	return sqrt(x * x + y * y + z * z);
}

#endif
