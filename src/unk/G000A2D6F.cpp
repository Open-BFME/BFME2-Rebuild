#include "GameClient/GameWindow.h"
#include "GameClient/WinInstanceData.h"
#include "GameClient/GadgetListBoxWindow.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000A2D6F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000A2D6F size=514 name=?W3DGadgetListBoxDraw@@YAXPAVGameWindow@@PAVWinInstanceData@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000A2F71 size=448 name=?W3DGadgetListBoxImageDraw@@YAXPAVGameWindow@@PAVWinInstanceData@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000A3131 size=18 name=?draw@Rva000A3131Window@@UAEHPAVWinInstanceData@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int GadgetListBoxWindow::draw(WinInstanceData *instData)
{
	W3DGadgetListBoxDraw(this, instData);
	return 1;
}
