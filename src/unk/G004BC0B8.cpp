#include "GameLogic/Module/AODCrushCollide.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"
#include "GameLogic/Damage.h"
#include "GameLogic/FXList.h"
#include "GameLogic/ObjectCreationList.h"
#include "GameLogic/ObjectFilter.h"
#include "GameLogic/Module/AODCrushCollideModuleData.h"
#include "GameLogic/Module/PhysicsBehavior.h"
#include "GameLogic/Module/ContainModule.h"
#include "GameLogic/Module/HordeContainInterface.h"
#include "Common/ThingTemplate.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004BC0B8 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x004BC0B8 size=558 name=?onCollide@AODCrushCollide@@UAEXPAVObject@@PBVCoord3D@@1@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
void AODCrushCollide::onCollide(Object *other, const Coord3D *loc, const Coord3D *normal)
{
	if (!other)
		return;

	Object *self = getObject();
	const PhysicsBehavior *otherPhysics = static_cast<const PhysicsBehavior *>(other->m_physics);
	if (otherPhysics && otherPhysics->m_bfme5C)
		return;
	if (self->isEffectivelyDead())
		return;
	if (self->testModelConditionState(static_cast<ModelConditionFlagType>(0xD7)))
		return;
	const PhysicsBehavior *selfPhysics = static_cast<const PhysicsBehavior *>(self->m_physics);
	if (selfPhysics && selfPhysics->m_bfme5C)
		return;
	if (other->getRelationship(self) == ALLIES)
		return;

	Object *container = self->m_containedBy;
	if (container)
	{
		ContainModuleInterface *contain = container->m_contain;
		if (contain)
		{
			HordeContainInterface *horde = contain->getHordeContainInterface();
			if (horde)
				horde->hordeSlot76(self, other);
		}
	}

	if (other->isEffectivelyDead())
		return;
	const PhysicsBehavior *crushedPhysics = static_cast<const PhysicsBehavior *>(other->m_physics);
	if (!crushedPhysics || crushedPhysics->m_bfme5C)
		return;

	if (!m_unk0x2C)
	{
		m_unk0x2C = true;
		self->setModelConditionState(1 * 32 + 9);
		TheGameLogic->friend_awakenUpdateModule(self, this, TheGameLogic->m_frame + BfmeLogicFramesPerSecond * 2);
		m_unk0x24 = TheGameLogic->m_frame + BfmeLogicFramesPerSecond * 2;
	}
	m_unk0x24 = TheGameLogic->m_frame + BfmeLogicFramesPerSecond * 2;

	DamageInfo info;
	const ModuleData *moduleData = getModuleData();
	const AODCrushCollideModuleData *data = static_cast<const AODCrushCollideModuleData *>(moduleData);
	Bool special = data->m_specialObject.accepts(other, self->getControllingPlayer());
	Real amount;
	if (special)
	{
		info.in.m_damageType = data->m_specialDamageType;
		info.in.m_deathType = data->m_specialDeathType;
		amount = data->m_specialDamage;
	}
	else
	{
		info.in.m_damageType = data->m_damageType;
		info.in.m_deathType = data->m_deathType;
		amount = data->m_damage;
	}
	info.in.m_sourceID = self->getID();
	info.in.m_amount = amount;
	other->attemptDamage(&info);
	m_unk0x28 = other->getID();

	if (special)
	{
		DamageInfo selfInfo;
		selfInfo.in.m_damageType = data->m_selfDamageType;
		selfInfo.in.m_deathType = data->m_selfDeathType;
		selfInfo.in.m_sourceID = other->getID();
		selfInfo.in.m_amount = data->m_selfDamage;
		self->attemptDamage(&selfInfo);
	}

	const FXList *fx;
	ObjectCreationList *ocl;
	switch (static_cast<signed char>(other->getTemplate()->m_deadCollideSize))
	{
	case 0:
		fx = data->m_smallFXList;
		ocl = const_cast<ObjectCreationList *>(data->m_smallObjectCreationList);
		break;
	case 1:
		fx = data->m_mediumFXList;
		ocl = const_cast<ObjectCreationList *>(data->m_mediumObjectCreationList);
		break;
	default:
		fx = data->m_largeFXList;
		ocl = const_cast<ObjectCreationList *>(data->m_largeObjectCreationList);
		break;
	}
	if (fx)
		FXList::doFXObj(fx, other, self);
	if (ocl)
		ocl->create(other, self, 0);
}

// FUNCTION: BFME2 0x004BC2E6 size=63 name=?update@AODCrushCollide@@UAE?AW4UpdateSleepTime@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UpdateSleepTime AODCrushCollide::update()
{
	if (m_unk0x2C)
	{
		if (m_unk0x24 < TheGameLogic->m_frame)
		{
			getObject()->clearModelConditionState(1 * 32 + 9);
			m_unk0x2C = false;
		}
		return UPDATE_SLEEP_NONE;
	}
	return UPDATE_SLEEP_FOREVER;
}
