// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005088C8 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/WeaponEffects/DamageNugget.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"

extern const FieldParse DamageNuggetFieldParse[];

// FUNCTION: BFME2 0x005088C8 size=6 name=?Rva005088C8Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
const FieldParse *DamageNugget::getFieldParse()
{
	return DamageNuggetFieldParse;
}

// FUNCTION: BFME2 0x005088CE size=34 name=?buildFieldParse@Rva005088CE@@SAXAAVMultiIniFieldParse@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void DamageNugget::buildFieldParse(MultiIniFieldParse &p)
{
	p.add(WeaponEffectNugget::getFieldParse());
	p.add(DamageNuggetFieldParse);
}

// FUNCTION: BFME2 0x005088F0 size=53 name=?parseFromINI@DamageNugget@@SAXPAVINI@@PAX1PBX@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void DamageNugget::parseFromINI(INI *ini, void *instance, void *store, const void *userData)
{
	MultiIniFieldParse multi;
	buildFieldParse(multi);
	ini->initFromINIMulti(instance, multi);
}
