// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005D796F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "GameLogic/AISpellBookBuffTerrain.h"
#include "Common/ThingTemplate.h"
#include "GameLogic/Object.h"
#include "GameLogic/TerrainLogic.h"
#include "GameLogic/Waypoint.h"

// FUNCTION: BFME2 0x005D796F size=154 name=?shouldActivate@Rva005D791C@@UAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D7A42 size=113 name=?rva005D7A42@Rva005D7A42@@QAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D7AEC size=64 name=?shouldActivate@AISpellBookBuffTerrain@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Bool AISpellBookBuffTerrain::shouldActivate(Object *obj)
{
	Object *unit = m_base.findUnitInCombat(obj->getControllingPlayer(), true, true);
	if (unit != NULL && !unit->getTemplate()->isKindOf(KINDOF_HERO))
		return checkTargetPosition(unit->getPosition(), obj);
	return false;
}
// FUNCTION: BFME2 0x005D7B65 size=160 name=?shouldActivate@AISpellBookEnshroudingMist@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D7C3E size=312 name=?rva005D7C3E@Rva005EE816@@QAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D7D93 size=111 name=?shouldActivate@AISpellBookStructureBreaker@@QAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D7E45 size=83 name=?findWaypointByName@@YAPAVWaypoint@@VAsciiString@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Waypoint *findWaypointByName(AsciiString name)
{
	Waypoint *way = TheTerrainLogic->getFirstWaypoint();
	while (way)
	{
		if (way->m_name.compare(name) == 0)
			break;
		way = way->m_next;
	}
	return way;
}
