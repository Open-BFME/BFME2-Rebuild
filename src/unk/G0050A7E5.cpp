// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0050A7E5 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "GameLogic/WeaponEffects/GrabNugget.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"

// The shared WeaponEffectNugget field table (RequiredUpgradeNames, ForbiddenUpgradeNames, SpecialObjectFilter).
const FieldParse *getWeaponEffectNuggetFieldParse();

// FUNCTION: BFME2 0x0050A7E5 size=77 name=?parseFromINI@GrabNugget@@SAXPAVINI@@PAX1PBX@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void GrabNugget::parseFromINI(INI *ini, void *instance, void *store, const void *userData)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "ContainTargetOnEffect", INI::parseBool, NULL, offsetof(GrabNugget, m_containTargetOnEffect) },
		{ "ImpactTargetOnEffect", INI::parseBool, NULL, offsetof(GrabNugget, m_impactTargetOnEffect) },
		{ "RemoveTargetFromOtherContain", INI::parseBool, NULL, offsetof(GrabNugget, m_removeTargetFromOtherContain) },
		{ "ShockWaveAmount", INI::parseReal, NULL, offsetof(GrabNugget, m_shockWaveAmount) },
		{ "ShockWaveRadius", INI::parseReal, NULL, offsetof(GrabNugget, m_shockWaveRadius) },
		{ "ShockWaveTaperOff", INI::parseReal, NULL, offsetof(GrabNugget, m_shockWaveTaperOff) },
		{ "ShockWaveSpeed", INI::parseReal, NULL, offsetof(GrabNugget, m_shockWaveSpeed) },
		{ "ShockWaveZMult", INI::parseReal, NULL, offsetof(GrabNugget, m_shockWaveZMult) },
		{ NULL, NULL, NULL, 0 }
	};

	MultiIniFieldParse p;
	p.add(getWeaponEffectNuggetFieldParse());
	p.add(dataFieldParse);
	ini->initFromINIMulti(instance, p);
}
