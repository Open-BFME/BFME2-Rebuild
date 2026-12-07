// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0045906E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/EnragedBehavior.h"
#include "GameLogic/Module/EnragedBehaviorModuleData.h"
#include "GameLogic/Module/AIUpdate.h"
#include "GameLogic/Object.h"
// FUNCTION: BFME2 0x0045906E size=87 name=?rva0045906E@Rva0045906E@@QAEX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void EnragedBehavior::applyEnragedState(Bool enraged)
{
	Object *object = getObject();
	if (enraged)
	{
		object->setStatus(OBJECT_STATUS_ENRAGED, true);
		object->setWeaponSetFlag((WeaponSetType)22);
		AIUpdateInterface *ai = object->getAI();
		if (ai != NULL)
			ai->chooseLocomotorSet(8);
	}
	else
	{
		object->setStatus(OBJECT_STATUS_ENRAGED, false);
		object->clearWeaponSetFlag((WeaponSetType)22);
		AIUpdateInterface *ai = object->getAI();
		if (ai != NULL)
			ai->chooseLocomotorSet(0);
	}
}

// FUNCTION: BFME2 0x004590C5 size=33 name=?rva004590C5@Rva004590C5@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void EnragedBehavior::startEnraged()
{
	const EnragedBehaviorModuleData *data = getEnragedBehaviorModuleData();
	m_unk0x20 = data->m_enragedLifeTimer;
	applyEnragedState(true);
	setWakeFrame(getObject(), UPDATE_SLEEP_NONE);
}

// FUNCTION: BFME2 0x004590E6 size=35 name=?rva004590E6@Rva004590C5@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void EnragedBehavior::stopEnraged()
{
	m_unk0x20 = 0.0f;
	applyEnragedState(false);
	setWakeFrame(getObject(), UPDATE_SLEEP_FOREVER);
}
// FUNCTION: BFME2 0x00459109 size=75 name=?rva00459109@EnragedBehavior@@UAEHXZ evidence=X:proven (vtable) tier=B hypothesis:mm1-gap-unit
