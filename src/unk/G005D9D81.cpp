// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005D9D81 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005D9D81 size=64 name=?rva005D9D81@Rva005D9D81@@QAE_NPBURva005D9D81Pos@@0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D9E02 size=16 name=?rva005D9E02@Rva005D9E02@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D9E12 size=332 name=?shouldActivate@AISpecialPowerEnemyTypeKiller@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D9F97 size=313 name=?shouldActivate@AISpecialPowerElendil@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005DA109 size=568 name=?shouldActivate@AISpecialPowerCaptureBuilding@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005DA37A size=334 name=?shouldActivate@AISpecialPowerSelfBuff@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "GameLogic/AISpecialPowerCaptureBuilding.h"
#include "GameLogic/AISpecialPowerElendil.h"
#include "GameLogic/AISpecialPowerEnemyTypeKiller.h"
#include "GameLogic/AISpecialPowerSelfBuff.h"
#include "Common/KindOf.h"
#include "Common/ThingTemplate.h"
#include "GameLogic/ExperienceTracker.h"
#include "GameLogic/Module/AIUpdate.h"
#include "GameLogic/Module/AISpecialPowerUpdate.h"
#include "GameLogic/Module/BodyModule.h"
#include "GameLogic/Object.h"
#include "GameLogic/PartitionFilterAcceptByKindOf.h"
#include "GameLogic/PartitionFilterAlive.h"
#include "GameLogic/PartitionFilterPlayerAffiliation.h"
#include "GameLogic/PartitionManager.h"
#include "GameLogic/Rva003959FA.h"

bool Rva005D9D81::rva005D9D81(const Rva005D9D81Pos *a, const Rva005D9D81Pos *b)
{
	Coord3D delta;
	delta.x = b->getPosition()->x;
	delta.y = b->getPosition()->y;
	delta.x -= a->getPosition()->x;
	delta.y -= a->getPosition()->y;
	if (delta.x * delta.x + delta.y * delta.y > 10000.0f)
		return true;
	return false;
}

void Rva005D9E02::rva005D9E02()
{
	m_flagsC |= 0x04000000;
	m_flagsF |= 0x40000800;
	m_flagsA |= 0x00000400;
}

// Fires when the hurt source has a target and enemies around it outnumber its allies. Low-rank
// enemies that are not banners count; every other object counts as an ally.
bool AISpecialPowerElendil::shouldActivate(Object *source)
{
	if (source->getAI()->getCurrentVictim() && source->getBodyModule()->getHealthRatio() < 0.7f)
	{
		Player *player = source->getControllingPlayer();
		ObjectIterator iter = ThePartitionManager->iterateObjectsInRange(source->getPosition(), getRadius(),
			FROM_CENTER_3D, &PartitionFilterAlive().And(
				PartitionFilterPlayerAffiliation(player, ALLOW_ALLIES | ALLOW_ENEMIES, true)), 1);
		UnsignedInt allies = 0;
		UnsignedInt enemies = 0;

		for (Object *other = iter.next(); other; other = iter.next())
		{
			if (source->getRelationship(other) == ENEMIES)
			{
				if (other->getExperienceTracker()->m_unk0x24 <= 1 && !other->getTemplate()->isKindOf(KINDOF_BANNER))
					++enemies;
			}
			else
				++allies;
		}
		if (enemies > allies)
			return true;
	}
	return false;
}

// Fires when the source has a target and is nearly dead, or is hurt and the enemies within
// range outnumber the allies.
bool AISpecialPowerSelfBuff::shouldActivate(Object *source)
{
	if (source->getAI()->getCurrentVictim())
	{
		if (source->getBodyModule()->getHealthRatio() < 0.4f)
			return true;
		if (source->getBodyModule()->getHealthRatio() < 0.7f)
		{
			Player *player = source->getControllingPlayer();
			ObjectIterator iter = ThePartitionManager->iterateObjectsInRange(source->getPosition(), 50.0f,
				FROM_CENTER_3D, &PartitionFilterAlive().And(
					PartitionFilterPlayerAffiliation(player, ALLOW_ALLIES | ALLOW_ENEMIES, true)), 1);
			UnsignedInt allies = 0;
			UnsignedInt enemies = 0;
			for (Object *other = iter.next(); other; other = iter.next())
			{
				if (source->getRelationship(other) == ENEMIES)
				{
					if (countsAsEnemy(other))
						++enemies;
				}
				else if (countsAsAlly(other))
					++allies;
			}
			if (enemies > allies)
				return true;
		}
	}
	return false;
}

// Targets the weakest enemy within range that is of a wanted kind and a valid target.
bool AISpecialPowerEnemyTypeKiller::shouldActivate(Object *source)
{
	if (sourceHasVictim(source))
	{
		setTargetObject(NULL);
		Player *player = source->getControllingPlayer();
		ObjectIterator iter = ThePartitionManager->iterateObjectsInRange(source->getPosition(), getRadius(),
			FROM_CENTER_3D, &PartitionFilterAlive().And(
				PartitionFilterPlayerAffiliation(player, ALLOW_ENEMIES, true)), 1);
		addWantedKinds();
		for (Object *other = iter.next(); other; other = iter.next())
		{
			if (other->isAnyKindOf(m_wantedKinds) && isWantedTarget(source, other))
			{
				if (getTargetObject())
				{
					if (other->getBodyModule()->getHealthRatio() < getTargetObject()->getBodyModule()->getHealthRatio())
						setTargetObject(other);
				}
				else
					setTargetObject(other);
			}
		}
	}
	return getTargetObject() ? true : false;
}

// Targets the first unreserved capturable structure of another player within range, unless
// a combatant or hero of an enemy stands near that structure.
bool AISpecialPowerCaptureBuilding::shouldActivate(Object *source)
{
	if (!source->testModelConditionState((ModelConditionFlagType)0x70)
		&& !(source->getAI()->getCurrentVictim() && source->getAI()->getCurrentVictim()->m_specialAbilityReservationOwnerID != 0))
	{
		KindOfMaskType kinds;
		KindOfMaskType noKinds;
		kinds.set(KINDOF_STRUCTURE);
		kinds.set(KINDOF_CAPTURABLE);
		ObjectIterator iter = ThePartitionManager->iterateObjectsInRange(source->getPosition(), 200.0f,
			FROM_CENTER_3D, &PartitionFilterAlive().And(
				PartitionFilterPlayerAffiliation(source->getControllingPlayer(), ALLOW_ENEMIES | ALLOW_NEUTRAL, true).And(
					PartitionFilterAcceptByKindOf(kinds, noKinds))), 0);

		Object *building = NULL;
		for (Object *other = iter.next(); other && !building; other = iter.next())
		{
			if (other->m_specialAbilityReservationOwnerID == 0)
				building = other;
		}
		if (building)
		{
			kinds.clear();
			kinds.set(KINDOF_CAN_ATTACK);
			kinds.set(KINDOF_HERO);
			iter = ThePartitionManager->iterateObjectsInRange(building->getPosition(), 200.0f,
				FROM_CENTER_3D, &PartitionFilterAlive().And(
					PartitionFilterPlayerAffiliation(source->getControllingPlayer(), ALLOW_ENEMIES, true).And(
						Rva003959FA(kinds))), 0);
			if (!iter.next())
			{
				setTargetObject(building);
				return true;
			}
		}
	}
	return false;
}
