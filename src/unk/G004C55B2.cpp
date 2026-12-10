#include "Common/INI.h"
#include "GameLogic/Module/SiegeDeploySpecialPowerModuleData.h"
#include "GameLogic/Module/SiegeDeploySpecialPower.h"
#include "GameLogic/Module/DeflectSpecialPower.h"
#include "GameLogic/Object.h"
#include "GameLogic/Module/ProjectileUpdateInterface.h"
#include "Common/ThingTemplate.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004C55B2 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x004C55B2 size=74 name=?onCollide@DeflectSpecialPower@@UAEXPAVObject@@PBVCoord3D@@1@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void DeflectSpecialPower::onCollide(Object *other, const Coord3D *loc, const Coord3D *normal)
{
	if (!m_unk0x3C || !other)
		return;

	if (!other->getTemplate()->isKindOf(KINDOF_DEFLECT_BY_SPECIAL_POWER))
		return;

	for (BehaviorModule **behavior = other->getBehaviorModules(); *behavior; ++behavior)
	{
		ProjectileUpdateInterface *projectile = (*behavior)->getProjectileUpdateInterface();
		if (projectile)
			projectile->rva0045B4E2((int)m_object);
	}
}
// FUNCTION: BFME2 0x004C55FC size=117 name=?update@DeflectSpecialPower@@UAE?AW4UpdateSleepTime@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UpdateSleepTime DeflectSpecialPower::update()
{
	if (!m_unk0x3C && !m_unk0x3D)
		return UPDATE_SLEEP_FOREVER;

	if (m_object->rva0028B7C8())
	{
		if (m_unk0x3C)
		{
			m_unk0x3C = false;
			m_object->clearModelConditionState(158u);
			return UPDATE_SLEEP_FOREVER;
		}
	}
	else if (m_unk0x3D && !m_unk0x3C)
	{
		m_unk0x3D = false;
		m_unk0x3C = true;
		m_object->setModelConditionState(158u);
	}
	return UPDATE_SLEEP_NONE;
}
// FUNCTION: BFME2 0x004C569F size=27 name=?buildFieldParse@SiegeDeploySpecialPowerModuleData@@SAXAAVMultiIniFieldParse@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void SiegeDeploySpecialPowerModuleData::buildFieldParse(MultiIniFieldParse &p)
{
	SpecialPowerUpdateModuleData::buildFieldParse(p);
	static const FieldParse dataFieldParse[] = {
		{ "LowerDelay", INI::parseDurationUnsignedInt, 0, 0x18 },
		{ "RaiseDelay", INI::parseDurationUnsignedInt, 0, 0x1C },
		{ "EvacuatePassengersOnDeploy", INI::parseBool, 0, 0x20 },
		{ "EvacuateCrewOnDeploy", INI::parseBool, 0, 0x21 },
		{ "SkipAdjustPosition", INI::parseBool, 0, 0x22 },
		{ "WallSearchDistance", INI::parseReal, 0, 0x24 },
		{ "AwayFromWallWaitDist", INI::parseReal, 0, 0x28 },
		{ "ExtraWallDistance", INI::parseReal, 0, 0x2C },
		{ 0, 0, 0, 0 }
	};
	p.add(dataFieldParse);
}
// FUNCTION: BFME2 0x004C56BA size=124 name=??0SiegeDeploySpecialPower@@QAE@PAVThing@@PBVModuleData@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
SiegeDeploySpecialPower::SiegeDeploySpecialPower(Thing *thing, const ModuleData *moduleData)
	: SpecialPowerUpdateModule(thing, moduleData),
	  m_phase(0),
	  m_unk0x3C(0),
	  m_unk0x40(INVALID_ID),
	  m_unk0x44(INVALID_ID),
	  m_unk0x48(0.0f, 0.0f, 0.0f),
	  m_approachPoint(0.0f, 0.0f, 0.0f),
	  m_unk0x60(false),
	  m_dockPosition(0.0f, 0.0f, 0.0f),
	  m_stopRequested(false)
{
}
