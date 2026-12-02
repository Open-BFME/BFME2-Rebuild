// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0050BD45 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "GameLogic/WeaponEffects/LuaEventNugget.h"

// FUNCTION: BFME2 0x0050BD45 size=55 name=??0LuaEventNugget@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
LuaEventNugget::LuaEventNugget()
	: m_luaEvent()
	, m_radius(0.0f)
	, m_sendToEnemies(false)
	, m_sendToAllies(false)
	, m_sendToNeutral(false)
{
}

// FUNCTION: BFME2 0x0050BD7C size=5 name=?rva0050BD7C@Rva004FF363@@QAE_NHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Bool LuaEventNugget::slot02(const ProjectileNuggetFireInfo *info, Int arg)
{
	return true;
}
