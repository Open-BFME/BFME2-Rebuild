// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000A08A9 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/GadgetStaticText.h"
#include "GameClient/GadgetStaticTextWindow.h"

// FUNCTION: BFME2 0x000A08A9 size=24 name=?input@Rva000A0C42Window@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetStaticTextWindow::input(unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	return GadgetStaticTextInput(this, msg, mData1, mData2);
}

// FUNCTION: BFME2 0x000A08C1 size=24 name=?system@Rva000A0C42Window@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
WindowMsgHandledType GadgetStaticTextWindow::system(unsigned int msg, unsigned int mData1, unsigned int mData2)
{
	return GadgetStaticTextSystem(this, msg, mData1, mData2);
}

