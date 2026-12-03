// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00717390 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WWMath/Quaternion.h"

// FUNCTION: BFME2 0x00717390 size=62 name=?Scale@Quaternion@@QAEXM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void Quaternion::Scale(float scale)
{
	const float x = X;
	const float y = Y;
	const float z = Z;
	const float w = W;

	X = x * scale;
	Y = scale * y;
	Z = z * scale;
	W = w * scale;
}

// FUNCTION: BFME2 0x007173D0 size=10 name=??AVector3@@QAEAAMH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
