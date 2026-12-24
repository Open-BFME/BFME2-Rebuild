// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0045AF14 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <math.h>
#include "GameLogic/Module/DualWeaponBehavior.h"
#include "GameLogic/Module/DualWeaponBehaviorModuleData.h"
#include "GameLogic/Module/AIUpdate.h"
#include "GameLogic/AI.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"
#include "Common/ModelState.h"
#include "Common/ThingTemplate.h"

// Indices in the weapon set name table (CLOSE_RANGE, RAMPAGE).
static const WeaponSetType CLOSE_RANGE = (WeaponSetType)7;
static const WeaponSetType RAMPAGE = (WeaponSetType)8;

// FUNCTION: BFME2 0x0045AF14 size=527 name=?update@DualWeaponBehavior@@UAE?AW4UpdateSleepTime@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UpdateSleepTime DualWeaponBehavior::update()
{
	const DualWeaponBehaviorModuleData *data = static_cast<const DualWeaponBehaviorModuleData *>(m_moduleData);
	Object *object = getObject();
	AIUpdateInterface *ai = object->getAI();
	if (ai == NULL)
		return UPDATE_SLEEP_FOREVER;
	if (object->isEffectivelyDead())
		return UPDATE_SLEEP_FOREVER;

	if (object->getWeaponSetFlags().test(RAMPAGE))
		return (UpdateSleepTime)BfmeLogicFramesPerSecond;
	Object *container = object->getContainedBy();
	if (container != NULL && !container->getTemplate()->isKindOf(KINDOF_HORDE))
		return (UpdateSleepTime)BfmeLogicFramesPerSecond;

	// With UseHordeRangeWeapon a horde member follows the weapon set of its horde.
	if (data->m_useHordeRangeWeapon && container != NULL && container->getTemplate()->isKindOf(KINDOF_HORDE))
	{
		if (container->getWeaponSetFlags().test(CLOSE_RANGE))
		{
			object->setWeaponSetFlag(CLOSE_RANGE);
			object->setModelConditionState(MODELCONDITION_WEAPONSTATE_CLOSE_RANGE);
		}
		else
		{
			object->clearWeaponSetFlag(CLOSE_RANGE);
			object->clearModelConditionState(MODELCONDITION_WEAPONSTATE_CLOSE_RANGE);
		}
	}
	else if (!object->testModelConditionState(MODELCONDITION_USING_SPECIAL_ABILITY))
	{
		Bool forceClose = m_unk0x20;
		Object *enemy = NULL;
		if (!forceClose)
		{
			Real range = data->m_switchWeaponOnCloseRangeDistance;
			if (data->m_useRealVictimRange && ai->getCurrentVictim() != NULL)
			{
				enemy = ai->getCurrentVictim();
				Real dx = object->getPosition()->x - enemy->getPosition()->x;
				Real dy = object->getPosition()->y - enemy->getPosition()->y;
				Real dz = object->getPosition()->z - enemy->getPosition()->z;
				if (dx * dx + dy * dy + dz * dz > range * range)
					enemy = NULL;
			}
			else
				enemy = TheAI->findClosestEnemy(object, range, AI::CAN_ATTACK | AI::UNFOGGED | 0x40, NULL, NULL, 0);
			if (enemy != NULL && fabs(enemy->getPosition()->z - object->getPosition()->z) > range * 0.5f)
				enemy = NULL;

			if (data->m_useCloseRangeWhileMounted && object->testModelConditionState(MODELCONDITION_MOUNTED))
				forceClose = true;
		}

		if (forceClose)
		{
			if (!object->getWeaponSetFlags().test(CLOSE_RANGE))
			{
				object->setWeaponSetFlag(CLOSE_RANGE);
				object->setModelConditionState(MODELCONDITION_WEAPONSTATE_CLOSE_RANGE);
			}
			return (UpdateSleepTime)BfmeLogicFramesPerSecond;
		}

		UnsignedInt now = TheGameLogic->getFrame();
		Int wait = data->m_minimumSwitchTime - now + m_unk0x24;
		if (wait > 0)
			return (UpdateSleepTime)wait;
		m_unk0x24 = now;

		if (enemy == NULL || enemy->isEffectivelyDead())
		{
			if (object->getWeaponSetFlags().test(CLOSE_RANGE))
			{
				object->clearWeaponSetFlag(CLOSE_RANGE);
				object->clearModelConditionState(MODELCONDITION_WEAPONSTATE_CLOSE_RANGE);
			}
			return (UpdateSleepTime)BfmeLogicFramesPerSecond;
		}
		if (!object->getWeaponSetFlags().test(CLOSE_RANGE))
		{
			object->setWeaponSetFlag(CLOSE_RANGE);
			object->setModelConditionState(MODELCONDITION_WEAPONSTATE_CLOSE_RANGE);
		}
	}
	return (UpdateSleepTime)BfmeLogicFramesPerSecond;
}

// FUNCTION: BFME2 0x0045B123 size=7 name=?get@Rva0045B123ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0045B12A size=10 name=?get@Rva0045B12AByteChase32Field@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
