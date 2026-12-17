// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0042F9B9 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/InGameUI.h"
// FUNCTION: BFME2 0x0042F9B9 size=13 name=?set@Rva0042F9B9ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0042F9C6 size=20 name=?Rva0042F9C6InGameUISlot48Zero@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva0042F9C6InGameUISlot48Zero()
{
	return TheInGameUI->getGUICommand() == NULL;
}
