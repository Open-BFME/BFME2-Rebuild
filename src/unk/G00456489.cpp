// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00456489 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/BuildingBehaviorModuleData.h"
#include "GameLogic/ObjectCreationList.h"

// FUNCTION: BFME2 0x00456489 size=65 name=??0BuildingBehaviorModuleData@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
BuildingBehaviorModuleData::BuildingBehaviorModuleData()
{
}

// FUNCTION: BFME2 0x004564E6 size=58 name=??1BuildingBehaviorModuleData@@UAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00456520 size=29 name=?bfmeGoBUC@@YAXPAVBfmeSubBUC@@PAX111@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void bfmeGoBUC(BfmeSubBUC *ocl, void *primaryObj, void *primary, void *secondary, void *lifetimeFrames)
{
	if (ocl)
		ocl->create(primaryObj, primary, secondary, (int)lifetimeFrames);
}
