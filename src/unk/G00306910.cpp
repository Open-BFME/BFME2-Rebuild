// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00306910 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/INI.h"
#include "GameClient/W3DDebrisDraw.h"
#include "GameLogic/Module/ModuleData.h"

// FUNCTION: BFME2 0x00306910 size=294 name=?xfer@Rva00306910@@QAEXPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00306A48 size=6 name=?GetSnapshotName@Module@@MBEPBDXZ evidence=X:proven (GetSnapshotName slot 2) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00306A4E size=16 name=?Rva00113BA0@@YAHPAVGenSlot08@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00306A5E size=16 name=?AsObject@@YAPAVObject@@PAVThing@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00306A6E size=45 name=?friend_newModuleData@W3DDebrisDraw@@SAPAVModuleData@@PAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
ModuleData *W3DDebrisDraw::friend_newModuleData(INI *ini)
{
	ModuleData *data = new ModuleData;
	if (ini)
		ini->initFromINI(data, 0);
	return data;
}
