// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004270FA name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "Common/INI.h"
#include "GameLogic/AutoResolveArmor.h"

extern const char *TheAutoResolveUnitNames[];

// FUNCTION: BFME2 0x004270FA size=11 name=?rva004270FA@Rva00427157@@QAEMH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
float AutoResolveArmor::getCoefficient(int unitType)
{
	return m_coefficient[unitType];
}

// FUNCTION: BFME2 0x00427105 size=15 name=?rva00427105@Rva00427105@@QBEMMH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
float AutoResolveModifier::scale(float value, int unitType) const
{
	return value * m_factor[unitType];
}

// FUNCTION: BFME2 0x00427114 size=67 name=?Rva00427114Parse@@YAXPAVINI@@PAVRva00427157@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void parseAutoResolveArmorCoefficient(INI *ini, AutoResolveArmor *armor)
{
	const char *unitName = ini->getNextToken();
	float coefficient = ini->dup_002EE10(ini->getNextToken());
	armor->m_coefficient[ini->scanIndexList(unitName, TheAutoResolveUnitNames)] = coefficient;
}
