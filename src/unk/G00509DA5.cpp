// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00509DA5 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/WeaponEffects/MetaImpactNugget.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"

const FieldParse *getWeaponEffectNuggetFieldParse();
extern const FieldParse MetaImpactNuggetFieldParse[];
extern const FieldParse shockWaveFieldParse[];

// FUNCTION: BFME2 0x00509DA5 size=6 name=?Rva00509DA5Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
const FieldParse *getShockWaveFieldParse()
{
	return shockWaveFieldParse;
}

// FUNCTION: BFME2 0x00509DAB size=77 name=?parseFromINI@MetaImpactNugget@@SAXPAVINI@@PAX1PBX@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void MetaImpactNugget::parseFromINI(INI *ini, void *instance, void *store, const void *userData)
{
	MultiIniFieldParse p;
	p.add(getWeaponEffectNuggetFieldParse());
	p.add(MetaImpactNuggetFieldParse);
	ini->initFromINIMulti(instance, p);
}
