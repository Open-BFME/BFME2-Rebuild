// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0053EBF3 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/CommandButton.h"
#include "GameClient/GadgetPushButton.h"
#include "GameClient/GameWindow.h"

// FUNCTION: BFME2 0x0053EBF3 size=46 name=?Rva0053EBF3@@YA_NPAVGameWindow@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Bool shouldCommandButtonFlash(GameWindow *button)
{
	if (button->winIsHidden())
		return FALSE;
	const CommandButton *command = GadgetButtonGetCommandButton(button);
	return command && command->getFlashCount() > 0;
}

// FUNCTION: BFME2 0x0053EC21 size=25 name=?Rva0053EC21@@YAXPAVGameWindow@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
