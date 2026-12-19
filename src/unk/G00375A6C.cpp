// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00375A6C name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/W3DView.h"
#include "GameLogic/Object.h"
#include "GameLogic/AerialPathfind.h"

// FUNCTION: BFME2 0x00375A6C size=7 name=?get@Rva00375A6CDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Int Rva00375A6CDwordField::get() const
{
	return m_value;
}

// FUNCTION: BFME2 0x00375A73 size=116 name=?rva00375A73@AerialPathfinder@@QAE_NPAVRva00375A73Context@@MPAURva00375A73Coord@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool AerialPathfinder::rva00375A73(Rva00375A73Context *context, float distance, Rva00375A73Coord *result)
{
	if (distance < 0.0f)
		return false;

	context->start(1, 4000, 1000.0f, 1000.0f, 0, 0);
	if (!context->enabled)
		return false;

	context->distance = distance;
	if (!TheSplineService->rva00311974(context, false, 0))
		return false;

	*static_cast<Coord3D *>(result) = context->m_position;
	return true;
}

// FUNCTION: BFME2 0x00375AE7 size=16 name=?rva00375AE7@Object@@QBEMPBV1@@Z evidence=P:provisional (wb-assert) tier=B hypothesis:mm1-gap-unit
Real Object::rva00375AE7(const Object *other) const
{
	return Get3DCenterDistanceSquared(other->getPosition());
}
