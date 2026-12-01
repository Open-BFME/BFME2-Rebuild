// cl: /O1
#include "GameClient/AptPlayer.h"
extern int g_Va00E06544;
extern int g_Va00E06548;
extern int g_Va00E04904;
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00516D09 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00516D09 size=68 name=?Rva00516D09@@YAPAUAptOnlineSubScreen@@PAVAptOnline@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00516D4D size=68 name=?Create@AptOnlineLogin@@SAPAUAptOnlineSubScreen@@PAVAptOnline@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00516D91 size=65 name=?Create@AptOnlineHome@@SAPAUAptOnlineSubScreen@@PAVAptOnline@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00516DD2 size=56 name=?Rva00516DD2@@YAPAUAptOnlineSubScreen@@PAVAptOnline@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00516E0A size=6 name=?Rva00516E0AGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00516E0AGet(void)
{
	return g_Va00E06544;
}
// FUNCTION: BFME2 0x00516E10 size=56 name=?Rva00516E10@@YAPAUAptOnlineSubScreen@@PAVAptOnline@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00516E48 size=6 name=?Rva00516E48Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00516E48Get(void)
{
	return g_Va00E06548;
}
// FUNCTION: BFME2 0x00516E4E size=68 name=?Rva00516E4E@@YAPAUAptOnlineSubScreen@@PAVAptOnline@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00516E92 size=21 name=?Rva00516E92Enable@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00516E92Enable(void)
{
	if (g_Va00E04904 != 0)
		g_bfmeAptWindowManager->enable();
}
