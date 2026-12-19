// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000A1616 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/GadgetSlider.h"
#include "GameClient/GadgetHorizontalSliderWindow.h"

// FUNCTION: BFME2 0x000A1616 size=24 name=?input@Rva000A1616Window@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetHorizontalSliderWindow::input(unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	return GadgetHorizontalSliderInput(this, msg, mData1, mData2);
}

// FUNCTION: BFME2 0x000A162E size=24 name=?system@Rva000A1616Window@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetHorizontalSliderWindow::system(unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	return GadgetHorizontalSliderSystem(this, msg, mData1, mData2);
}

// FUNCTION: BFME2 0x000A165E size=6 name=?vfunc_0x1C@Rva000A15FE@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-gap-unit
GameWindowFactory GadgetHorizontalSliderWindow::getWindowFactory()
{
	return &GadgetHorizontalSliderWindow::create;
}

