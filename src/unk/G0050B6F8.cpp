// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0050B6F8 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/WeaponEffects/HordeAttackNugget.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"
#include "GameLogic/Weapon.h"

// FUNCTION: BFME2 0x0050B6F8 size=77 name=?parseFromINI@HordeAttackNugget@@SAXPAVINI@@PAX1PBX@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void HordeAttackNugget::parseFromINI(INI *ini, void *instance, void *store, const void *userData)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "ClosestMemberOnly", INI::parseBool, 0, offsetof(HordeAttackNugget, m_closestMemberOnly) },
		{ "LockWeaponSlot", INI::parseLookupList, TheWeaponSlotTypeNamesLookupList, offsetof(HordeAttackNugget, m_lockWeaponSlot) },
		{ 0, 0, 0, 0 }
	};

	MultiIniFieldParse p;
	p.add(WeaponEffectNugget::getFieldParse());
	p.add(dataFieldParse);
	ini->initFromINIMulti(instance, p);
}
