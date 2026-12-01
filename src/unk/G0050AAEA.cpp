// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0050AAEA name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"
#include "GameLogic/WeaponEffects/SlaveAttackNugget.h"


// The nugget adds no fields of its own: the class table is empty.
static const FieldParse s_slaveAttackNuggetFieldParse[] =
{
	{ 0, 0, 0, 0 }
};

// FUNCTION: BFME2 0x0050AAEA size=77 name=?parseFromINI@SlaveAttackNugget@@SAXPAVINI@@PAX1PBX@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void SlaveAttackNugget::parseFromINI(INI *ini, void *instance, void *store, const void *userData)
{
	MultiIniFieldParse parse;
	parse.add(WeaponEffectNugget::getCommonFieldParse());
	parse.add(s_slaveAttackNuggetFieldParse, 0);
	ini->initFromINIMulti(instance, parse);
}
