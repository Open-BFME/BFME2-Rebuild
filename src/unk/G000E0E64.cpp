extern bool bfmeOnlyEmissiveDraws;

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000E0E64 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000E0E64 size=6 name=?Rva000E0E64OnlyEmissiveDraws@@YA_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool Rva000E0E64OnlyEmissiveDraws()
{
	return bfmeOnlyEmissiveDraws;
}
// FUNCTION: BFME2 0x000E0E6A size=7 name=?get@Rva000E0E6ADwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

#include "WWMath/Vector3.h"

// FUNCTION: BFME2 0x000E0E71 size=54 name=?Update_Min@Vector3@@QAEXABV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
extern void (Vector3::*const Vector3UpdateMin)(const Vector3 &) = &Vector3::Update_Min;
// FUNCTION: BFME2 0x000E0EA7 size=54 name=?Update_Max@Vector3@@QAEXABV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
extern void (Vector3::*const Vector3UpdateMax)(const Vector3 &) = &Vector3::Update_Max;
