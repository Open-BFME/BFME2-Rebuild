// cl: /O1
#include "GameClient/GameWindow.h"
#include "GameClient/WinInstanceData.h"
#include "GameClient/Image.h"
#include "GameClient/GadgetCheckBox.h"
#include "GameClient/GadgetCheckBoxWindow.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000A434C name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000A434C size=8 name=?getEnabledColor2@@YAIPAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int getEnabledColor2(GameWindow *window)
{
	return window->m_instData.m_enabledDrawData[2].color;
}
// FUNCTION: BFME2 0x000A4354 size=8 name=?getEnabledBorderColor2@@YAIPAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int getEnabledBorderColor2(GameWindow *window)
{
	return window->m_instData.m_enabledDrawData[2].borderColor;
}
// FUNCTION: BFME2 0x000A4374 size=24 name=?input@Rva000A4783Window@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetCheckBoxWindow::input(unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	return GadgetCheckBoxInput(this, msg, mData1, mData2);
}

// FUNCTION: BFME2 0x000A438C size=24 name=?system@Rva000A4783Window@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetCheckBoxWindow::system(unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	return GadgetCheckBoxSystem(this, msg, mData1, mData2);
}

