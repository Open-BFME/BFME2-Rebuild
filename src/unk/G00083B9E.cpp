// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00083B9E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WWMath/Matrix3D.h"

// FUNCTION: BFME2 0x00083B9E size=54 name=??_0Coord3D@@QAEAAV0@M@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00083BD4 size=32 name=?Get_Translation@Matrix3D@@QBE?AVVector3@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Select the overload that returns the translation vector by value.
Vector3 (Matrix3D::*const MatrixTranslationGetter)(void) const = &Matrix3D::Get_Translation;

// FUNCTION: BFME2 0x00083BF4 size=150 name=?mulVector3@Matrix3D@@QBEXABVVector3@@AAV2@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
typedef void (Matrix3D::*VectorMultiplier)(const Vector3 &, Vector3 &) const;
inline VectorMultiplier GetVectorMultiplier()
{
    return &Matrix3D::mulVector3;
}
