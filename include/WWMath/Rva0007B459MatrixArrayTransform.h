// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Rva0007B459MatrixArrayTransform.h: the map's placeholder name for the in-place
// point-array transform (Zero Hour's Matrix3D::mulVector3Array). Retail reads the
// object as three four-float rows, the Matrix3D layout.
#pragma once
#ifndef BFME2_RVA0007B459MATRIXARRAYTRANSFORM_H
#define BFME2_RVA0007B459MATRIXARRAYTRANSFORM_H

#include "WWMath/Matrix3D.h"

class Rva0007B459MatrixArrayTransform : public Matrix3D
{
public:
	void transform_inplace(Vector3 *inout, int count) const;
};

#endif
