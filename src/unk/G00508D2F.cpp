// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00508D2F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/WeaponEffects/SpecialModelConditionNugget.h"
#include "GameLogic/WeaponEffects/ParalyzeNugget.h"
#include "GameLogic/Object.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"
#include "Common/BitFlags.h"

const FieldParse *Rva00507552Get();	// the WeaponEffectNugget field table

// FUNCTION: BFME2 0x00508D2F size=77 name=?parseFromINI@SpecialModelConditionNugget@@SAXPAVINI@@PAX1PBX@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void SpecialModelConditionNugget::parseFromINI(INI *ini, void *instance, void *store, const void *userData)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "ModelConditionNames", INI::parseAsciiStringVector, NULL, offsetof(SpecialModelConditionNugget, m_modelConditionNames) },
		{ "ModelConditionDuration", INI::parseDurationUnsignedInt, NULL, offsetof(SpecialModelConditionNugget, m_modelConditionDuration) },
		{ 0, 0, 0, 0 }
	};
	MultiIniFieldParse p;
	p.add(Rva00507552Get());
	p.add(dataFieldParse);
	ini->initFromINIMulti(instance, p);
}

// FUNCTION: BFME2 0x00508D7C size=149 name=?rva00508D7C@SpecialModelConditionNugget@@QAEXHPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void SpecialModelConditionNugget::doEffectObject(const ProjectileNuggetFireInfo *info, Object *victim)
{
	if (victim == NULL)
		return;
	for (UnsignedInt i = 0; i < m_modelConditionNames.size(); ++i)
	{
		AsciiString name = m_modelConditionNames[i];
		Int bit = BitFlags<591>::getSingleBitFromName(name.str());
		ModelConditionFlagType flag = (ModelConditionFlagType)bit;
		victim->setSpecialModelConditionState(flag, m_modelConditionDuration);
	}
}

// FUNCTION: BFME2 0x00508EBF size=77 name=?parseFromINI@ParalyzeNugget@@SAXPAVINI@@PAX1PBX@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void ParalyzeNugget::parseFromINI(INI *ini, void *instance, void *store, const void *userData)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "Radius", INI::parseReal, NULL, offsetof(ParalyzeNugget, m_radius) },
		{ "Duration", INI::parseDurationUnsignedInt, NULL, offsetof(ParalyzeNugget, m_duration) },
		{ "DamageArc", INI::parseAngleReal, NULL, offsetof(ParalyzeNugget, m_damageArc) },
		{ "ParalyzeFX", INI::parseFXList, NULL, offsetof(ParalyzeNugget, m_paralyzeFX) },
		{ 0, 0, 0, 0 }
	};
	MultiIniFieldParse p;
	p.add(Rva00507552Get());
	p.add(dataFieldParse);
	ini->initFromINIMulti(instance, p);
}
