#include "GameLogic/WeaponEffects/SpawnAndFadeNugget.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0050B8DB name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0050B8DB size=77 name=?parseFromINI@SpawnAndFadeNugget@@SAXPAVINI@@PAX1PBX@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void SpawnAndFadeNugget::parseFromINI(INI *ini, void *instance, void *store, const void *userData)
{
	static const FieldParse myFieldParse[] =
	{
		{ "ObjectTargetFilter",	iniParseObjectFilter,	NULL, offsetof(SpawnAndFadeNugget, m_objectTargetFilter) },
		{ "SpawnedObjectName",	INI::parseAsciiString,	NULL, offsetof(SpawnAndFadeNugget, m_spawnedObjectName) },
		{ "SpawnOffset",		INI::parseCoord3D,		NULL, offsetof(SpawnAndFadeNugget, m_spawnOffset) },
		{ 0, 0, 0, 0 }
	};
	MultiIniFieldParse p;
	p.add(WeaponEffectNugget::getFieldParse());
	p.add(myFieldParse);
	ini->initFromINIMulti(instance, p);
}
