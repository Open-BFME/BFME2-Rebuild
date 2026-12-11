// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004C7CAD name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/PlayerUpgradeSpecialPowerModuleData.h"
#include "GameLogic/Module/PlayerUpgradeSpecialPower.h"
#include "GameLogic/Object.h"
#include "Common/Player.h"
#include "Common/Upgrade.h"
#include "Common/UpgradeInstance.h"

// FUNCTION: BFME2 0x004C7CAD size=187 name=?doSpecialPower@PlayerUpgradeSpecialPower@@UAEXI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void PlayerUpgradeSpecialPower::doSpecialPower(unsigned int commandOptions)
{
	if (getObject()->isDisabled())
		return;

	startPowerRecharge(1.0f);
	_STL::vector<AsciiString> upgradeNames(
		static_cast<const PlayerUpgradeSpecialPowerModuleData *>(m_moduleData)->m_upgradeName);
	for (unsigned int i = 0; i < upgradeNames.size(); ++i)
	{
		const UpgradeTemplate *upgrade = TheUpgradeCenter->findUpgrade(upgradeNames[i]);
		if (!upgrade)
			return;
		if (upgrade->getUpgradeType() == UPGRADE_TYPE_PLAYER)
		{
			Player *player = getObject()->getControllingPlayer();
			player->addUpgrade(upgrade, UPGRADE_STATUS_COMPLETE, 0);
		}
	}
	triggerSpecialPower(NULL);
}

// FUNCTION: BFME2 0x004C7D68 size=80 name=??0PlayerUpgradeSpecialPowerModuleData@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
PlayerUpgradeSpecialPowerModuleData::PlayerUpgradeSpecialPowerModuleData()
{
	m_upgradeName.clear();
}
