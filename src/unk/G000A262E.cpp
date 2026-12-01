// cl: /O1
#include "GameClient/GameWindow.h"
#include "GameClient/WinInstanceData.h"
#include "GameClient/Image.h"
#include "GameClient/GadgetListBox.h"
#include "GameClient/GadgetListBoxWindow.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000A262E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000A262E size=11 name=?getDisabledImage4@@YAPBVImage@@PAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
const Image * getDisabledImage4(GameWindow *window)
{
	return window->m_instData.m_disabledDrawData[4].image;
}
// FUNCTION: BFME2 0x000A2639 size=11 name=?getDisabledColor1@@YAIPAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int getDisabledColor1(GameWindow *window)
{
	return window->m_instData.m_disabledDrawData[1].color;
}
// FUNCTION: BFME2 0x000A2644 size=11 name=?getDisabledBorderColor1@@YAIPAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int getDisabledBorderColor1(GameWindow *window)
{
	return window->m_instData.m_disabledDrawData[1].borderColor;
}
// FUNCTION: BFME2 0x000A264F size=11 name=?getHiliteImage4@@YAPBVImage@@PAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
const Image * getHiliteImage4(GameWindow *window)
{
	return window->m_instData.m_hiliteDrawData[4].image;
}
// FUNCTION: BFME2 0x000A265A size=11 name=?getHiliteColor1@@YAIPAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int getHiliteColor1(GameWindow *window)
{
	return window->m_instData.m_hiliteDrawData[1].color;
}
// FUNCTION: BFME2 0x000A2665 size=11 name=?getHiliteBorderColor1@@YAIPAVGameWindow@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int getHiliteBorderColor1(GameWindow *window)
{
	return window->m_instData.m_hiliteDrawData[1].borderColor;
}
// FUNCTION: BFME2 0x000A2688 size=39 name=?dispatch@Rva00791F70CallbackHost@@QAEXHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetListBoxWindow::input(unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	if (m_inputFunc)
		return m_inputFunc(this, msg, mData1, mData2);
	return GadgetListBoxInput(this, msg, mData1, mData2);
}
// FUNCTION: BFME2 0x000A26AF size=24 name=?system@Rva000A3131Window@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetListBoxWindow::system(unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	return GadgetListBoxSystem(this, msg, mData1, mData2);
}
// FUNCTION: BFME2 0x000A26DF size=24 name=?input@Rva000A26DFWindow@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetMultiListBoxWindow::input(unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	return GadgetListBoxMultiInput(this, msg, mData1, mData2);
}
// FUNCTION: BFME2 0x000A2727 size=6 name=?vfunc_0x1C@Rva000A2670@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-gap-unit
GameWindowFactory GadgetListBoxWindow::getWindowFactory()
{
	return &GadgetListBoxWindow::create;
}
// FUNCTION: BFME2 0x000A272D size=6 name=?vfunc_0x1C@Rva000A26C7@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-gap-unit
GameWindowFactory GadgetMultiListBoxWindow::getWindowFactory()
{
	return &GadgetMultiListBoxWindow::create;
}
// FUNCTION: BFME2 0x000A2733 size=6 name=?vfunc_0x1C@Rva000A26F7@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-gap-unit
GameWindowFactory GadgetImageListBoxWindow::getWindowFactory()
{
	return &GadgetImageListBoxWindow::create;
}
// FUNCTION: BFME2 0x000A2739 size=6 name=?vfunc_0x1C@Rva000A270F@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-gap-unit
GameWindowFactory GadgetImageMultiListBoxWindow::getWindowFactory()
{
	return &GadgetImageMultiListBoxWindow::create;
}
