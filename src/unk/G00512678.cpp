// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00512678 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/UnicodeString.h"
#include "GameClient/AptPlayer.h"
#include "GameClient/BfmeAptGameWindow.h"
// FUNCTION: BFME2 0x00512678 size=7 name=?get@Rva00512678DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0051267F size=13 name=?set@Rva0051267FDwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0051268C size=94 name=??0_bfme_AptGameWindow@@QAE@PAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005126F5 size=90 name=??1_bfme_AptGameWindow@@UAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
_bfme_AptGameWindow::~_bfme_AptGameWindow()
{
}
// FUNCTION: BFME2 0x0051274F size=136 name=?rva0051274F@_bfme_AptGameWindow@@QAEHHII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int _bfme_AptGameWindow::rva0051274F(int message, unsigned int data1, unsigned int data2)
{
	UnicodeString text;
	WindowMsgReply reply;
	reply.data = data2;
	switch (message)
	{
	case 0x1d:
		if (data1 != 2000)
			return MSG_IGNORED;
		*reply.window = this;
		break;
	case 0x17:
		if (data1 == 1)
		{
			*reply.takesFocus = true;
			g_bfmeAptWindowManager->setFocusWindow(this);
		}
		else if (g_bfmeAptWindowManager->getFocusWindow() == this)
			g_bfmeAptWindowManager->setFocusWindow(0);
		break;
	case 2:
		if (g_bfmeAptWindowManager && g_bfmeAptWindowManager->getFocusWindow() == this)
			g_bfmeAptWindowManager->setFocusWindow(0);
		break;
	case GWM_CREATE:
		break;
	default:
		return MSG_IGNORED;
	}
	return MSG_HANDLED;
}
