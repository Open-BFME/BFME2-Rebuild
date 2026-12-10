// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0014D241 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0014D241 size=6 name=?Rva0014D241Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0014D247 size=71 name=?Set@BoneTransform@@QAEXABVMatrix3D@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0014D28E size=301 name=?Get_Matrix3D@HTreePivotTransform@@QBEXAAVMatrix3D@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "WW3D2/pivot.h"

void BoneTransform::Set(const Matrix3D &m)
{
	Rotation = Build_Quaternion(m);
	Translation.X = m[0][3];
	Translation.Y = m[1][3];
	Translation.Z = m[2][3];
}
