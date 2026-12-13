// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004BD6DA name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x004BD6DA size=52 name=?bfmeGo1026F@CivilianSpawnCollide@@UAEXHHH@Z evidence=X:proven (vtable) tier=B hypothesis:mm1-gap-unit
#include "GameLogic/Module/CivilianSpawnCollide.h"
#include "GameLogic/Module/CivilianSpawnCollideModuleData.h"
#include "GameLogic/Object.h"
#include "GameLogic/GameLogic.h"

void CivilianSpawnCollide::onCollide(Object *other, const Coord3D *loc, const Coord3D *normal)
{
	if (!other)
		return;

	const ModuleData *moduleData = getModuleData();
	const CivilianSpawnCollideModuleData *data = static_cast<const CivilianSpawnCollideModuleData *>(moduleData);
	if (data->m_deleteObjectFilter.accepts(other, getObject()->getControllingPlayer()))
		TheGameLogic->destroyObject(other);
}
