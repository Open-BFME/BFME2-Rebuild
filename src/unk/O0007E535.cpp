#include "WWMath/AABoxClass.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O0007E535 name-evidence=Z
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0007E535 size=44 name=?Init@AABoxClass@@QAEXABVVector3@@0@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
void (AABoxClass::*AABoxClassInit)(const Vector3 &, const Vector3 &) = &AABoxClass::Init;
// FUNCTION: BFME2 0x0007E561 size=128 name=?Init_Min_Max@AABoxClass@@QAEXABVVector3@@0@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
void AABoxClass::Init_Min_Max(const Vector3 &min, const Vector3 &max)
{
	Center = (min + max) * 0.5f;
	Extent = (max - min) * 0.5f;
}
