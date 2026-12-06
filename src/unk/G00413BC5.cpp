// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00413BC5 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/LivingWorldAutoResolveReinforcementSchedule.h"

// FUNCTION: BFME2 0x00413BC5 size=61 name=?getRoundForArmyNumber@LivingWorldAutoResolveReinforcementSchedule@@QAEHH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

int LivingWorldAutoResolveReinforcementSchedule::getRoundForArmyNumber(int armyNumber)
{
	_STL::map<int, int>::iterator it = m_rounds.find(armyNumber);
	if (it == m_rounds.end()) {
		if (m_rounds.empty())
			return 0;
		_STL::map<int, int>::iterator last = m_rounds.end();
		--last;
		return (armyNumber - last->first) * m_armyNumberStride + last->second;
	}
	return it->second;
}

// FUNCTION: BFME2 0x00413C02 size=323 name=?Rva00413C02Parse@@YAXPAVINI@@PAX1PBD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
