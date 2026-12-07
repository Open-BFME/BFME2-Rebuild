// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0053B1CF name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/PlayerList.h"
#include "GameClient/CommandButton.h"
#include "GameClient/ControlBar.h"
#include "GameClient/GadgetPushButton.h"
#include "GameClient/GameWindow.h"
// FUNCTION: BFME2 0x0053B1CF size=141 name=?rva0053B1CF@ControlBar@@QAE?AW4CBCommandStatus@@PAVGameWindow@@I@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
CBCommandStatus ControlBar::rva0053B1CF(GameWindow *control, unsigned int gadgetMessage)
{
	if (control == NULL)
		return CBC_COMMAND_NOT_USED;
	CommandButton *commandButton = GadgetButtonGetCommandButton(control);
	if (!control->isPushButton())
		return CBC_COMMAND_NOT_USED;
	if (commandButton == NULL)
		return CBC_COMMAND_NOT_USED;
	if (ThePlayerList->rva002A7DD0())
		return CBC_COMMAND_NOT_USED;
	commandButton->m_window = control;
	CBCommandStatus status = processCommandUI(commandButton, gadgetMessage != 0x4009, gadgetMessage == 0x400B);
	if (GadgetButtonGetCommandButton(control) == commandButton && commandButton->m_command != 16)
		GadgetButtonSetEnabledImage_Rva002C0433(control, commandButton->rva0035B19E());
	return status;
}
