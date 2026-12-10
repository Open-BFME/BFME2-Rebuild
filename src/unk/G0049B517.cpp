// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0049B517 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/AttributeModifierAuraUpdate.h"
#include "GameLogic/Module/AttributeModifierAuraUpdateModuleData.h"
// FUNCTION: BFME2 0x0049B517 size=7 name=?rva0049B517@Rva0049B517@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0049B51E size=66 name=?Rva0049B51EParse@@YAXPAVINI@@PAX1PBX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0049B560 size=118 name=??0AttributeModifierAuraUpdate@@QAE@PAVThing@@PBVModuleData@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
AttributeModifierAuraUpdate::AttributeModifierAuraUpdate(Thing *thing, const ModuleData *moduleData) :
	UpdateModule(thing, moduleData)
{
	setWakeFrame(getObject(), UPDATE_SLEEP_NONE);
	const ModuleData *rawData = getModuleData();
	if (static_cast<const AttributeModifierAuraUpdateModuleData *>(rawData)->m_startsActive)
		giveSelfUpgrade();
}
