// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004B3CC2 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/DelayedUpgrade.h"
#include "GameLogic/Object.h"
// FUNCTION: BFME2 0x004B3CC2 size=121 name=?upgradeImplementation@DelayedUpgrade@@MAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void DelayedUpgrade::upgradeImplementation()
{
	const ModuleData *moduleData = getModuleData();
	UnsignedInt delay = static_cast<const DelayedUpgradeModuleData *>(moduleData)->m_delayTime;
	DelayedUpgradeUpdateInterface *upgradeUpdate = NULL;
	Object *me = getObject();

	UpgradeMaskType activation;
	UpgradeMaskType conflicting;
	getUpgradeActivationMasks(activation, conflicting);

	for (BehaviorModule **u = me->getBehaviorModules(); *u; ++u)
	{
		if ((upgradeUpdate = (*u)->slot21()) != NULL)
		{
			if (upgradeUpdate->isTriggeredBy(activation))
				upgradeUpdate->setDelay(delay);
		}
	}
}
