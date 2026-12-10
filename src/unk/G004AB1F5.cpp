// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004AB1F5 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/WallUpgradeUpdate.h"
#include "GameLogic/Object.h"
#include "Common/NameKeyGenerator.h"
// FUNCTION: BFME2 0x004AB1F5 size=81 name=?rva004AB1F5@WallUpgradeUpdate@@SAPAVModule@@PAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WallUpgradeUpdate *WallUpgradeUpdate::rva004AB1F5(Object *object)
{
	static NameKeyType TheWallUpgradeUpdateNameKey = TheNameKeyGenerator->nameToKey("WallUpgradeUpdate");
	UpdateModule *module = object->findUpdateModule(TheWallUpgradeUpdateNameKey);
	return static_cast<WallUpgradeUpdate *>(module);
}
