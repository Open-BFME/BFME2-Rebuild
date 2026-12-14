// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005EE9CE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005EE9CE size=23 name=?rva005EE9CE@Rva005EE9CE@@QAEPAV1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "GameLogic/SkirmishAI/AISpellBookCombatStats.h"
#include "GameLogic/AISpellBookHeal.h"
#include "GameLogic/SkirmishAI/AIStatCollector.h"
#include "Common/Player.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Module/AIUpdate.h"
#include "GameLogic/Object.h"
#include "Common/ThingTemplate.h"

Rva005EE9CE *Rva005EE9CE::rva005EE9CE()
{
	m_friendlyCount = 0;
	m_enemyCount = 0;
	m_friendlyValue = 0.0f;
	m_enemyValue = 0.0f;
	return this;
}

// FUNCTION: BFME2 0x005EE9E5 size=59 name=?Rva005EE9E5@@YAHPBURva005EE9E5Record@@0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Int Rva005EE9E5(const Rva005EE9E5Record *first, const Rva005EE9E5Record *second)
{
	return first->m_friendlyCount == second->m_friendlyCount && first->m_friendlyValue == second->m_friendlyValue
		&& first->m_enemyCount == second->m_enemyCount && first->m_enemyValue == second->m_enemyValue;
}

// FUNCTION: BFME2 0x005EEA20 size=166 name=?findUnitInCombat@Rva005EEA20@@QAEPAVObject@@PAVPlayer@@_N1@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Object *AISpellBookBase::findUnitInCombat(Player *player, Bool ownUnits, Bool needsHealing)
{
	Rva002A8F24Record *record = TheSkirmishAIManager->rva002A8F24(player);
	AIPlayerObjectList *holder = record->m_objectList;
	ObjectID *const *range = holder->begin();
	ObjectID *it = range[0];
	ObjectID *end = range[1];
	Object *result = 0;
	for (; result == 0 && it != end; ++it)
	{
		Object *object = TheGameLogic->findObjectByID(*it);
		if (!object)
			continue;
		if (object->isKindOf(KINDOF_STRUCTURE))
			continue;
		if (!ownUnits && object->isKindOf(KINDOF_HERO))
			continue;
		Object *victim = object->getAI()->getCurrentVictim();
		if (!victim)
			continue;
		Player *controller = victim->getControllingPlayer();
		if (!controller->rva002AA245())
			continue;
		if (!needsHealing && victim->isKindOf(KINDOF_STRUCTURE))
			continue;
		result = object;
	}
	return result;
}

// FUNCTION: BFME2 0x005EEAC6 size=181 name=?findDenseStructureCenter@AISpellBookBase@@QAE_NPAVPlayer@@0PAVCoord3D@@@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
Bool AISpellBookBase::findDenseStructureCenter(Player *player, Player *viewer, Coord3D *center)
{
	Coord3D position;
	position.zero();
	*center = position;
	Rva002A8F24Record *record = TheSkirmishAIManager->rva002A8F24(player);
	AIStatCollector *collector = static_cast<AIStatCollector *>(record);
	AIStructureClusterSet *clusters = collector->m_structureClusters;
	UnsignedInt count = clusters->m_clusters.size();
	UnsignedInt largest = 0;
	for (UnsignedInt i = 0; i < count; ++i)
	{
		UnsignedInt objects = clusters->getClusterObjectCount(i);
		if (objects > largest)
		{
			clusters->getClusterCenter(&position, i);
			if (TheShroudManager->getShroudStatusForPlayer(viewer->getPlayerIndex(), &position) != CELLSHROUD_SHROUDED)
			{
				largest = objects;
				*center = position;
			}
		}
	}
	if (largest > 0)
		return true;
	return false;
}

// FUNCTION: BFME2 0x005EEBF6 size=412 name=?getStatsInCombatRange@AISpellBookBase@@QAEXPAVRva005EE9CE@@PAVObject@@M@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
