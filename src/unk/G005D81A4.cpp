// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005D81A4 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005D81A4 size=109 name=?shouldActivate@AISpellBookHeal@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D824A size=205 name=?shouldActivate@Rva005D8223@@UAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

#include "GameLogic/Object.h"
#include "GameLogic/AISpellBookHeal.h"

static const Real HEAL_RANGE = 350.0f;
static const Real HEAL_HEALTH_THRESHOLD = 0.8f;

Bool AISpellBookHeal::shouldActivate(Object *obj)
{
	Object *unit = m_base.findUnitInCombat(obj->getControllingPlayer(), true, true);
	if (unit == NULL)
		return false;

	Rva005EE9CE stats;
	stats.rva005EE9CE();
	m_base.getStatsInCombatRange(&stats, unit, HEAL_RANGE);
	if (stats.m_friendlyValue < HEAL_HEALTH_THRESHOLD)
		return rva005EE8DD(unit->getPosition(), obj);
	return false;
}
