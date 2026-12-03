// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005D9D81 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005D9D81 size=64 name=?rva005D9D81@Rva005D9D81@@QAE_NPBURva005D9D81Pos@@0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D9E02 size=16 name=?rva005D9E02@Rva005D9E02@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D9E12 size=332 name=?shouldActivate@AISpecialPowerEnemyTypeKiller@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D9F97 size=313 name=?shouldActivate@AISpecialPowerElendil@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005DA109 size=568 name=?shouldActivate@AISpecialPowerCaptureBuilding@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005DA37A size=334 name=?shouldActivate@AISpecialPowerSelfBuff@@UAE_NPAVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "GameLogic/Module/AISpecialPowerUpdate.h"

bool Rva005D9D81::rva005D9D81(const Rva005D9D81Pos *a, const Rva005D9D81Pos *b)
{
	Coord3D delta;
	delta.x = b->getPosition()->x;
	delta.y = b->getPosition()->y;
	delta.x -= a->getPosition()->x;
	delta.y -= a->getPosition()->y;
	if (delta.x * delta.x + delta.y * delta.y > 10000.0f)
		return true;
	return false;
}

void Rva005D9E02::rva005D9E02()
{
	m_flagsC |= 0x04000000;
	m_flagsF |= 0x40000800;
	m_flagsA |= 0x00000400;
}
