// cl: /O2 /G7 /arch:SSE
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G007236C0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x007236C0 size=37 name=?eval_overlap_collision@CollisionMath@@CA?AW4OverlapType@1@ABUCastResultStruct@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "WWMath/CollisionMath.h"
#include "WWMath/CastResultStruct.h"

CollisionMath::OverlapType CollisionMath::eval_overlap_collision(const CastResultStruct &result)
{
	if (result.Fraction < 1.0f)
		return BOTH;

	if (result.StartBad)
		return NEG;
	return POS;
}
