// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004A8F52 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/DelayedLuaEventUpdate.h"
#include "GameLogic/Object.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/LuaScriptEngine.h"
#include "GameLogic/PartitionManager.h"
#include "GameLogic/PartitionFilterAlive.h"
#include "GameLogic/PartitionFilterRelationship.h"
#include "GameLogic/PartitionFilterSameMapStatus.h"

// FUNCTION: BFME2 0x004A8F52 size=240 name=?update@DelayedLuaEventUpdate@@UAE?AW4UpdateSleepTime@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UpdateSleepTime DelayedLuaEventUpdate::update()
{
	Object *me = getObject();

	Int relationships = PartitionFilterRelationship::ALLOW_NEUTRAL;
	if (m_unk0x74)
		relationships = PartitionFilterRelationship::ALLOW_NEUTRAL | PartitionFilterRelationship::ALLOW_ALLIES;
	if (m_unk0x75)
		relationships |= PartitionFilterRelationship::ALLOW_ENEMIES;

	ObjectIterator iter = ThePartitionManager->iterateObjectsInRange(me->getPosition(), m_unk0x70, 0,
		&PartitionFilterRelationship(me, relationships, false).And(PartitionFilterAlive().And(PartitionFilterSameMapStatus(me))), 1);
	for (Object *obj = iter.next(); obj; obj = iter.next())
	{
		if (obj != me)
			TheLuaScriptEngine->DispatchEvent(m_unk0x20, obj, &m_events);
	}

	TheGameLogic->destroyObject(getObject());
	return UPDATE_SLEEP_NONE;
}
