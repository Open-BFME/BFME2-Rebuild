// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0050B16F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/WeaponEffects/OpenGateNugget.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"

// The shared WeaponEffectNugget field table (RequiredUpgradeNames, ForbiddenUpgradeNames, SpecialObjectFilter).
const FieldParse *getWeaponEffectNuggetFieldParse();

// FUNCTION: BFME2 0x0050B16F size=141 name=?rva0050B16F@DOTNugget@@QAE_NPAXPAVObject@@PBVCoord3D@@@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0050B23B size=77 name=?parseFromINI@OpenGateNugget@@SAXPAVINI@@PAX1PBX@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void OpenGateNugget::parseFromINI(INI *ini, void *instance, void *store, const void *userData)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "Radius", INI::parseReal, NULL, offsetof(OpenGateNugget, m_radius) },
		{ NULL, NULL, NULL, 0 }
	};

	MultiIniFieldParse p;
	p.add(getWeaponEffectNuggetFieldParse());
	p.add(dataFieldParse);
	ini->initFromINIMulti(instance, p);
}
