// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0009FD8D name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0009FD8D size=24 name=?input@Rva000A086DWindow@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0009FDA5 size=24 name=?system@Rva000A086DWindow@@UAE?AW4WindowMsgHandledType@@III@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "GameClient/GadgetTextEntry.h"

WindowMsgHandledType TextEntryWindow::input(unsigned int msg, unsigned int data1, unsigned int data2)
{
	return GadgetTextEntryInput(this, msg, data1, data2);
}

WindowMsgHandledType TextEntryWindow::system(unsigned int msg, unsigned int data1, unsigned int data2)
{
	return GadgetTextEntrySystem(this, msg, data1, data2);
}
