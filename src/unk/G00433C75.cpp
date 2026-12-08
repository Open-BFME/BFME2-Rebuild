// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00433C75 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/AptPlayer.h"
#include "GameClient/AptSaveLoad.h"
#include "GameClient/GadgetTextEntry.h"
// FUNCTION: BFME2 0x00433C75 size=125 name=?Rva00433C75@@YAXABVAsciiString@@_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00433CF2 size=8 name=?enable@Rva00433CF2ByteOneSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00433CFA size=13 name=?set@Rva00433CFADwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00433D07 size=27 name=?GadgetTextEntrySetMaxChars@@YAXPAVGameWindow@@G@Z evidence=X:map request (no_map_row, vtable split, 1 refs) tier=B hypothesis:mm1-gap-unit
void GadgetTextEntrySetMaxChars(GameWindow *window, unsigned short count)
{
	if (window)
	{
		GadgetTextEntryData *data = getTextEntryData(window);
		if (data)
			data->m_maxTextLen = count;
	}
}
// FUNCTION: BFME2 0x00433D22 size=5 name=?enable@Rva00433D22OneSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00433D27 size=21 name=?Rva00433D27Enable@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00433D27Enable()
{
	if (AptSaveLoad::s_instance)
		g_bfmeAptWindowManager->enable();
}
// FUNCTION: BFME2 0x00433D3C size=17 name=?Rva00433D3CClear@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00433D3CClear()
{
	if (AptSaveLoad::s_instance)
		AptSaveLoad::s_instance->m_flag29D = false;
}
