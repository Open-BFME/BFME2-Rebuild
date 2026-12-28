// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Matrix3DTranslateInline.h: Zero Hour's inline body of Matrix3D::Translate(float, float, float), for units where retail
// expands it. Matrix3D.h only declares the function; the out-of-line copy is in src/unk/O000D0B63.cpp.
#pragma once
#ifndef BFME2_MATRIX3DTRANSLATEINLINE_H
#define BFME2_MATRIX3DTRANSLATEINLINE_H

#include "WWMath/Matrix3D.h"

WWINLINE void Matrix3D::Translate(float x, float y, float z)
{
	Row[0][3] += (float)(Row[0][0] * x + Row[0][1] * y + Row[0][2] * z);
	Row[1][3] += (float)(Row[1][0] * x + Row[1][1] * y + Row[1][2] * z);
	Row[2][3] += (float)(Row[2][0] * x + Row[2][1] * y + Row[2][2] * z);
}

#endif
