// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004A33BE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#define DEFINE_STEALTHLEVEL_NAMES
#include "GameLogic/Module/StealthUpdate.h"
#include "GameLogic/Module/BroadcastStealthUpdateModuleData.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"

// FUNCTION: BFME2 0x004A33BE size=34 name=?rva004A33BE@@YAXAAVMultiIniFieldParse@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void BroadcastStealthUpdateModuleData::buildFieldParse(MultiIniFieldParse &parse)
{
	static const FieldParse fields[] =
	{
		{ "AllowKindOf", KindOfMaskType::parseFromINI, 0, offsetof(BroadcastStealthUpdateModuleData, m_allowKindOf) },
		{ "Radius", INI::parseReal, 0, offsetof(BroadcastStealthUpdateModuleData, m_radius) },
		{ "DelayBetweenUpdates", INI::parseInt, 0, offsetof(BroadcastStealthUpdateModuleData, m_delayBetweenUpdates) },
		{ "PersistantConditions", INI::parseBitString32, TheStealthLevelNames, offsetof(BroadcastStealthUpdateModuleData, m_persistentConditions) },
		{ 0, 0, 0, 0 }
	};

	parse.add(UpgradeMuxData::getFieldParse(), offsetof(BroadcastStealthUpdateModuleData, m_upgradeMuxData));
	parse.add(fields);
}
