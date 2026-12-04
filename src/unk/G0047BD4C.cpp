#include <list>
#include "GameLogic/Module/SiegeEngineContain.h"
#include "GameLogic/Object.h"
#include "GameLogic/Module/AIUpdate.h"
#include "GameLogic/ObjectFilter.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0047BD4C name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0047BD4C size=161 name=?removeFromContainList@SiegeEngineContain@@UAEXPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void SiegeEngineContain::removeFromContainList(Object *obj)
{
	const SiegeEngineContainModuleData *data = getSiegeEngineContainModuleData();
	if (data->m_crewFilter.accepts(obj, getObject()->getControllingPlayer()) && data->m_crewMax > 0)
	{
		m_units.remove(obj);
		--m_unitCount;
		obj->clearWeaponSetFlag((WeaponSetType)20);
		obj->clearModelConditionState((ModelConditionFlagType)(7 * 32 + 18));
		AIUpdateInterface *ai = obj->getAI();
		if (ai)
			ai->chooseLocomotorSet(LOCOMOTORSET_NORMAL);
	}
	else
	{
		obj->clearModelConditionState((ModelConditionFlagType)(6 * 32 + 17));
		OpenContain::removeFromContainList(obj);
	}
}

// FUNCTION: BFME2 0x0047BDED size=54 name=?removeAllContained@SiegeEngineContain@@QAEX_N@Z evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
void SiegeEngineContain::removeAllContained(Bool exposeStealthUnits)
{
	for (;;)
	{
		std::list<Object *>::iterator it = m_units.begin();
		if (it == m_units.end())
			break;
		Object *unit = *it;
		if (unit)
			removeFromContain(unit, exposeStealthUnits);
	}
	OpenContain::removeAllContained(exposeStealthUnits);
}

// FUNCTION: BFME2 0x0047BE23 size=41 name=?rva0047BE23@SiegeEngineContain@@QAEXH@Z evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
void SiegeEngineContain::containSlot34(Int)
{
	for (;;)
	{
		std::list<Object *>::iterator it = m_units.begin();
		if (it == m_units.end())
			break;
		Object *unit = *it;
		if (unit)
			removeFromContain(unit, false);
	}
}

// FUNCTION: BFME2 0x0047BE4C size=125 name=?iterateContained@SiegeEngineContain@@UAEXP6AXPAVObject@@PAX@Z1H@Z evidence=S:strong (vtable+position+layout) tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x0047BEC9 size=47 name=?rva0047BEC9@SiegeEngineContain@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void SiegeEngineContain::containSlot67()
{
	for (std::list<Object *>::reverse_iterator it = m_units.rbegin(); it != m_units.rend(); ++it)
		(*it)->rva0029A12B();
	OpenContain::containSlot67();
}
