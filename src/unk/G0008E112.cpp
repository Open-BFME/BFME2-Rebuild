#include "WWMath/Matrix3D.h"

#include "WWMath/Vector3.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0008E112 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0008E112 size=13 name=?get@Rva0008E112CmpBoolField@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0008E11F size=59 name=?Rotate_Z@Vector3@@QAEXMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void (Vector3::*const g_vector3RotateZ)(Real, Real) = &Vector3::Rotate_Z;
// FUNCTION: BFME2 0x0008E15A size=24 name=?Set_Translation@Matrix3D@@QAEXABVVector3@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
void (Matrix3D::*Matrix3DSetTranslation)(const Vector3 &v) = &Matrix3D::Set_Translation;
// FUNCTION: BFME2 0x0008E172 size=7 name=?get@Rva0008E172DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0008E179 size=7 name=?get@Rva0008E179FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0008E180 size=7 name=?get@Rva0008E180ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
