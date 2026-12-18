// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0008523A name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WWMath/Vector3.h"
#include <math.h>
// FUNCTION: BFME2 0x0008523A size=7 name=?apply@Rva0008523ADwordImmSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0008525E size=7 name=?get@Rva0008525EByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00085265 size=17 name=?rva00085265@Rva00085265@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00085276 size=15 name=?rva00085276@@YAXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
extern int g_screenFilterPass;

void setScreenFilterPass(int pass)
{
	if (pass != -1)
		g_screenFilterPass = pass;
}

// FUNCTION: BFME2 0x00085285 size=8 name=?clear@Rva00085285DwordClearer@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0008528D size=7 name=?inc@Rva0008528DDwordCounter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00085299 size=9 name=?rva00085299@Rva00085299@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000852A2 size=17 name=?Lerp@WWMath@@SAMMMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Real WWMath::Lerp(Real a, Real b, Real factor)
{
	return a + (b - a) * factor;
}
// FUNCTION: BFME2 0x000852B3 size=17 name=?rva000852B3@@YAMM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
float rva000852B3(float value)
{
	return acos(value);
}
// FUNCTION: BFME2 0x000852C4 size=51 name=??XCoord3D@@QAEAAV0@M@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000852F7 size=32 name=?Find_X_At_Z@Vector3@@SAMMABV1@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00085317 size=35 name=?Find_Y_At_Z@Vector3@@SAMMABV1@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0008533A size=202 name=?Rotate_Y@Matrix3D@@QAEXM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "WWMath/Matrix3D.h"
// Retain the shared inline's out-of-line copy in this unit.
static void (Matrix3D::*const RotateYEntry)(float) = &Matrix3D::Rotate_Y;
