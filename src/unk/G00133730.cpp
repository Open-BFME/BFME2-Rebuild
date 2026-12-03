// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00133730 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WWMath/Matrix4.h"

// FUNCTION: BFME2 0x00133730 size=235 name=??D@YA?AVVector4@@ABVMatrix4x4@@ABV0@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Vector4 operator*(const Matrix4x4 &a, const Vector4 &v)
{
	return Vector4(
		a[0][0] * v[0] + a[0][1] * v[1] + a[0][2] * v[2] + a[0][3] * v[3],
		a[1][0] * v[0] + a[1][1] * v[1] + a[1][2] * v[2] + a[1][3] * v[3],
		a[2][0] * v[0] + a[2][1] * v[1] + a[2][2] * v[2] + a[2][3] * v[3],
		a[3][0] * v[0] + a[3][1] * v[1] + a[3][2] * v[2] + a[3][3] * v[3]);
}

// FUNCTION: BFME2 0x001338A0 size=6 name=?Width@Rva001338A0@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001338B0 size=7 name=?Height@Rva001338A0@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001338C0 size=208 name=?Rva0092CC40BoxOutsideFrustum@@YA_NABVFrustumClass@@ABVAABoxClass@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
