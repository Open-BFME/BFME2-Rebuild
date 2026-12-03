// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0050B426 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/WeaponEffects/EmotionWeaponNugget.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"
#include "GameLogic/Module/EmotionNugget.h"

// FUNCTION: BFME2 0x0050B426 size=6 name=?Rva0050B426Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0050B42C size=77 name=?parseFromINI@EmotionWeaponNugget@@SAXPAVINI@@PAX1PBX@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void EmotionWeaponNugget::parseFromINI(INI *ini, void *instance, void *store, const void *userData)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "EmotionType", EmotionNuggetTemplate::IniParseEmotionType, 0, offsetof(EmotionWeaponNugget, m_emotionType) },
		{ "Radius", INI::parseReal, 0, offsetof(EmotionWeaponNugget, m_radius) },
		{ "Duration", INI::parseUnsignedInt, 0, offsetof(EmotionWeaponNugget, m_duration) },
		{ 0, 0, 0, 0 }
	};

	MultiIniFieldParse p;
	p.add(WeaponEffectNugget::getFieldParse());
	p.add(dataFieldParse);
	ini->initFromINIMulti(instance, p);
}
