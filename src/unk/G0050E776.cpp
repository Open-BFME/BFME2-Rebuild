// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0050E776 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/GameWindowManager.h"

// FUNCTION: BFME2 0x0050E776 size=30 name=?Rva0050E776Send@@YAHPAVGameWindow@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva0050E776Send(GameWindow *window, int position)
{
	// Sends the slider set-position message; the trailing message datum is unused.
	return TheWindowManager->winSendSystemMsg(window, 0x400D, position, 0);
}

// FUNCTION: BFME2 0x0050E794 size=39 name=?Rva0050E794@@YA_NPBVGameSlot@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
