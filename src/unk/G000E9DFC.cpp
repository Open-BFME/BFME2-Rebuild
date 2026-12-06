// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include "WWMath/Matrix3D.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000E9DFC name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000E9DFC size=7 name=?get@Rva000E9DFCFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000E9E27 size=204 name=?In_Place_Pre_Rotate_X@Matrix3D@@QAEXM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void (Matrix3D::*const g_preRotateX)(float) = &Matrix3D::In_Place_Pre_Rotate_X;
// FUNCTION: BFME2 0x000E9EF3 size=202 name=?In_Place_Pre_Rotate_Y@Matrix3D@@QAEXM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void (Matrix3D::*const g_preRotateY)(float) = &Matrix3D::In_Place_Pre_Rotate_Y;
// FUNCTION: BFME2 0x000E9FBD size=542 name=?postMul@Matrix3D@@QAEXABV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
typedef void (Matrix3D::*PostMulFn)(const Matrix3D &);
PostMulFn g_postMul = &Matrix3D::postMul;
