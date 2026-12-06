#include "WWMath/Vector3.h"
#include "WWMath/Vector4.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00711BB0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00711BB0 size=58 name=?Rva00711BB0Median@@YAMMMM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00711BF0 size=66 name=??ZVector4@@QAEAAV0@ABV0@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Vector4 &(Vector4::*g_vector4SubAssign)(const Vector4 &) = &Vector4::operator-=;
// FUNCTION: BFME2 0x00711C40 size=31 name=?Length2@Vector3@@QBEMXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
float (Vector3::*g_vector3Length2)() const = &Vector3::Length2;
// FUNCTION: BFME2 0x00711C60 size=165 name=?Rotate_X@Matrix3D@@QAEXMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00711D10 size=163 name=?Rotate_Y@Matrix3D@@QAEXMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00711DC0 size=163 name=?Rotate_Z@Matrix3D@@QAEXMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
