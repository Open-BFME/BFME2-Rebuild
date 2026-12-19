// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000A1316 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/GadgetSlider.h"
#include "GameClient/GadgetVerticalSliderWindow.h"

// FUNCTION: BFME2 0x000A1316 size=24 name=?input@Rva000A1CFBWindow@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetVerticalSliderWindow::input(unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	return GadgetVerticalSliderInput(this, msg, mData1, mData2);
}

// FUNCTION: BFME2 0x000A132E size=24 name=?system@Rva000A1CFBWindow@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetVerticalSliderWindow::system(unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	return GadgetVerticalSliderSystem(this, msg, mData1, mData2);
}

// FUNCTION: BFME2 0x000A135E size=6 name=?vfunc_0x1C@Rva000A12FE@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-gap-unit
GameWindowFactory GadgetVerticalSliderWindow::getWindowFactory()
{
	return &GadgetVerticalSliderWindow::create;
}

