// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00484739 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/SlaveWatcherBehavior.h"
#include "GameLogic/Module/SlaveWatcherBehaviorModuleData.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"
#include "GameLogic/Damage.h"
#include "Common/Upgrade.h"
// FUNCTION: BFME2 0x00484739 size=112 name=??1SlaveWatcherBehavior@@UAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
SlaveWatcherBehavior::~SlaveWatcherBehavior()
{
	const SlaveWatcherBehaviorModuleData *data = getSlaveWatcherBehaviorModuleData();
	if (data == NULL || !data->m_letSlaveLive)
	{
		if (m_slaveID != INVALID_ID)
		{
			Object *slave = TheGameLogic->findObjectByID(m_slaveID);
			if (slave != NULL)
				slave->kill(DAMAGE_FORCE, DEATH_EXTRA_2);
		}
	}
}

// FUNCTION: BFME2 0x004847A9 size=192 name=?update@SlaveWatcherBehavior@@UAE?AW4UpdateSleepTime@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UpdateSleepTime SlaveWatcherBehavior::update()
{
	const SlaveWatcherBehaviorModuleData *data = getSlaveWatcherBehaviorModuleData();
	Object *me = getObject();
	if (m_slaveID != INVALID_ID)
	{
		Object *slave = TheGameLogic->findObjectByID(m_slaveID);
		if (slave == NULL || slave->isEffectivelyDead())
		{
			const UpgradeTemplate *removeUpgrade = TheUpgradeCenter->findUpgrade(data->m_removeUpgrade);
			const UpgradeTemplate *grantUpgrade = TheUpgradeCenter->findUpgrade(data->m_grantUpgrade);
			if (removeUpgrade != NULL)
				me->removeUpgrade(removeUpgrade);
			if (grantUpgrade != NULL)
				me->giveUpgrade(grantUpgrade);
			me->updateUpgradeModules();
			m_slaveID = INVALID_ID;
			return UPDATE_SLEEP_FOREVER;
		}

		if (data->m_shareUpgrades && me->m_upgrades != m_sharedUpgrades)
		{
			m_sharedUpgrades = me->m_upgrades;
			slave->m_upgrades.orMask(m_sharedUpgrades);
			slave->updateUpgradeModules();
		}
	}
	return UPDATE_SLEEP_NONE;
}

// FUNCTION: BFME2 0x00484869 size=97 name=?rva00484869@SlaveWatcherBehavior@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void SlaveWatcherBehavior::setSlave(ObjectID slaveID)
{
	m_slaveID = slaveID;
	const SlaveWatcherBehaviorModuleData *data = getSlaveWatcherBehaviorModuleData();
	if (data->m_shareUpgrades)
	{
		Object *slave = TheGameLogic->findObjectByID(slaveID);
		if (slave != NULL)
		{
			m_sharedUpgrades = getObject()->m_upgrades;
			slave->m_upgrades.orMask(m_sharedUpgrades);
			slave->updateUpgradeModules();
		}
	}
	setWakeFrame(getObject(), UPDATE_SLEEP_NONE);
}
