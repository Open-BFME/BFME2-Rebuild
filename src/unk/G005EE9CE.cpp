// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005EE9CE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005EE9CE size=23 name=?rva005EE9CE@Rva005EE9CE@@QAEPAV1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "GameLogic/SkirmishAI/AISpellBookCombatStats.h"

Rva005EE9CE *Rva005EE9CE::rva005EE9CE()
{
	m_friendlyCount = 0;
	m_enemyCount = 0;
	m_friendlyValue = 0.0f;
	m_enemyValue = 0.0f;
	return this;
}

// FUNCTION: BFME2 0x005EE9E5 size=59 name=?Rva005EE9E5@@YAHPBURva005EE9E5Record@@0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Int Rva005EE9E5(const Rva005EE9E5Record *first, const Rva005EE9E5Record *second)
{
	return first->m_friendlyCount == second->m_friendlyCount && first->m_friendlyValue == second->m_friendlyValue
		&& first->m_enemyCount == second->m_enemyCount && first->m_enemyValue == second->m_enemyValue;
}

// FUNCTION: BFME2 0x005EEA20 size=166 name=?findUnitInCombat@Rva005EEA20@@QAEPAVObject@@PAVPlayer@@_N1@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005EEAC6 size=181 name=?findDenseStructureCenter@AISpellBookBase@@QAE_NPAVPlayer@@0PAVCoord3D@@@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005EEBF6 size=412 name=?getStatsInCombatRange@AISpellBookBase@@QAEXPAVRva005EE9CE@@PAVObject@@M@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
