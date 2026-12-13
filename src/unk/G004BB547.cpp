// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004BB547 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/CallHelpOnDamage.h"
#include "GameLogic/Module/CallHelpOnDamageModuleData.h"
#include "GameLogic/Damage.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"
#include "GameLogic/ObjectIterator.h"
#include "GameLogic/PartitionManager.h"
#include "GameLogic/PartitionFilterSamePlayer.h"
#include "GameLogic/Rva002614ECFilter.h"
#include "GameLogic/Rva0026185BFilter.h"
#include "GameLogic/Module/AIUpdate.h"

// FUNCTION: BFME2 0x004BB547 size=327 name=?onDamage@CallHelpOnDamage@@UAEXPAUDamageInfo@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void CallHelpOnDamage::onDamage(DamageInfo *damageInfo)
{
	const CallHelpOnDamageModuleData *data = static_cast<const CallHelpOnDamageModuleData *>(m_moduleData);
	if (!getDamageTypeFlag(data->m_damageTypes, damageInfo->in.m_damageType))
		return;

	UnsignedInt now = TheGameLogic->getFrame();
	if (now <= m_unk0x14)
		return;

	Object *attacker = NULL;
	if (data->m_moveToAttacker)
		attacker = TheGameLogic->findObjectByID(damageInfo->in.m_sourceID);
	if (!attacker)
		attacker = getObject();

	ObjectIterator iter = ThePartitionManager->iterateObjectsInRange(getObject()->getPosition(), data->m_callRadius, 1,
		&PartitionFilterSamePlayer(getObject()->getControllingPlayer()).And(
			Rva002614ECFilter(&data->m_validObjects, getObject()->getControllingPlayer(), true)).And(
			Rva0026185BFilter(true)), 0);
	for (Object *obj = iter.next(); obj != NULL; obj = iter.next())
	{
		AIUpdateInterface *ai = obj->m_ai;
		if (ai)
			ai->getAICommandInterface()->rva003C7653(attacker, CMD_FROM_SCRIPT);
	}
	m_unk0x14 = data->m_callDelay + now;
}
