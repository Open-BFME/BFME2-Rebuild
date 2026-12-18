// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00320607 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/GadgetTextEntry.h"
#include "GameClient/DisplayString.h"
#include "GameClient/WinInstanceData.h"

extern int g_Va00E032C8;

// FUNCTION: BFME2 0x00320607 size=6 name=?Rva00320607Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00320607Get()
{
	return g_Va00E032C8;
}

// FUNCTION: BFME2 0x0032060D size=25 name=?GadgetTextEntrySetValidationFlags@@YAXPAVGameWindow@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetTextEntrySetValidationFlags(GameWindow *window, int flags)
{
	if (window == 0)
		return;
	GadgetTextEntryData *data = getTextEntryData(window);
	if (data == 0)
		return;
	data->m_validationFlags |= flags;
}

// FUNCTION: BFME2 0x00320626 size=27 name=?bfmeGo924E@@YAXPAVBfmeKeyLC@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void bfmeGo924E(BfmeKeyLC *key, unsigned int flags)
{
	if (key == 0)
		return;
	GameWindow *window = (GameWindow *)key;
	GadgetTextEntryData *data = getTextEntryData(window);
	if (data == 0)
		return;
	data->m_validationFlags &= ~flags;
}

// FUNCTION: BFME2 0x00320641 size=99 name=?GadgetTextEntrySetFont@@YAXPAVGameWindow@@PAVGameFont@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Sets the font of the window's text and tooltip display strings and of the entry's own edit strings.
void GadgetTextEntrySetFont(GameWindow *window, GameFont *font)
{
	GadgetTextEntryData *data = getTextEntryData(window);
	DisplayString *string;

	string = window->winGetInstanceData()->getTextDisplayString();
	if (string)
		string->setFont(font);
	string = window->winGetInstanceData()->getTooltipDisplayString();
	if (string)
		string->setFont(font);

	if (data)
	{
		string = data->m_text;
		if (string)
			string->setFont(font);
		string = data->m_sText;
		if (string)
			string->setFont(font);
	}
}
