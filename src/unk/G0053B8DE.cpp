// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0053B8DE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/ControlBar.h"
#include "GameClient/GameWindow.h"

// FUNCTION: BFME2 0x0053B8DE size=7 name=?get@Rva0053B8DEByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0053B8F1 size=7 name=?rva0053B8F1@Rva0053B8F1@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0053B8F8 size=7 name=?get@Rva0053B8F8ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0053B914 size=50 name=?rva0053B914@ControlBar@@QAEXXZ evidence=X:proven (caller-this) tier=B hypothesis:mm1-gap-unit

// Forgets every structure-inventory entry and hides the command buttons.
void ControlBar::rva0053B914()
{
	for (int i = 0; i < 32; i++) {
		ControlBarInventoryEntries[i].control = NULL;
		ControlBarInventoryEntries[i].objectID = INVALID_ID;
		if (m_commandWindows[i] != NULL)
			m_commandWindows[i]->winHide(true);
	}
}
