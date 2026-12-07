// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0007E5E1 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0007E5E1 size=13 name=?get@Rva0007E5E1DivAvgField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007E60B size=76 name=?Normalize@Vector2@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007E657 size=79 name=?Rotate@Vector2@@QAEXM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "WWMath/Vector2.h"

void (Vector2::*pNormalize)(void) = &Vector2::Normalize;
void (Vector2::*const pRotate)(Real) = &Vector2::Rotate;
