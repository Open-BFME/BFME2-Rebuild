// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003F9EDF name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/INI.h"
#include "Common/INIException.h"
#include "GameClient/LivingWorldManager.h"

extern LivingWorldManager *TheLivingWorldManager;
extern const FieldParse LivingWorldArmyIconFields[];
const FieldParse *Rva0056B767Get();

// FUNCTION: BFME2 0x003F9EDF size=202 name=?parseLivingWorldArmyIconDefinition@@YAXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void parseLivingWorldArmyIconDefinition(INI *ini)
{
	if (ini->getLoadType() == INI_LOAD_CREATE_OVERRIDES)
		throw INIException(8, "Cannot override Living World objects in map.ini");
	if (ini->getLoadType() == INI_LOAD_RELOAD)
		throw INIException(8, "LivingWorldArmyIconTemplate does not support rapid iteration");

	Rva003F9FA9 *iconTemplate = TheLivingWorldManager->rva00214060(AsciiString(ini->getNextToken()));
	MultiIniFieldParse fields;
	fields.add(Rva0056B767Get());
	fields.add(LivingWorldArmyIconFields);
	ini->initFromINIMulti(iconTemplate, fields);
}
