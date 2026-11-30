// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O0007E535 name-evidence=Z
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include "WWMath/AABoxClass.h"
// FUNCTION: BFME2 0x0007E535 size=44 name=?Init@AABoxClass@@QAEXABVVector3@@0@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere

// FUNCTION: BFME2 0x0007E561 size=128 name=?Init_Min_Max@AABoxClass@@QAEXABVVector3@@0@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
void AABoxClass::Init_Min_Max(const Vector3 &min, const Vector3 &max)
{
	Center = (max + min) * 0.5f;
	Extent = (max - min) * 0.5f;
}
