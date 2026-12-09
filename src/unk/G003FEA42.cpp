// cl: /O1
#include "GameClient/AptPlayer.h"
#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include <stdio.h>
extern void *TheRva009C1A0COwner;
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003FEA42 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x003FEA42 size=48 name=?setPlayerPowerCapState@@YAX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void setPlayerPowerCapState(bool state)
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "SetPlayerPowerCapState", 1, state ? "_ring" : "_evenstar", 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FEA72 size=48 name=?setResourceIconState@@YAX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void setResourceIconState(bool state)
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "SetResourceIconState", 1, state ? "_show" : "_hide", 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FEAA2 size=36 name=?showMovieButton@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void showMovieButton()
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "SetMovieButtonState", 1, "_show", 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FEAC6 size=36 name=?hideMovieButton@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void hideMovieButton()
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "SetMovieButtonState", 1, "_hide", 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FEAEA size=36 name=?fadePalantirButtonsZero@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void fadePalantirButtonsZero()
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "FadePalantirButtons", 1, "0", 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FEB0E size=36 name=?fadePalantirButtonsOne@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void fadePalantirButtonsOne()
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "FadePalantirButtons", 1, "1", 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FEB32 size=36 name=?showObserverStuff@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void showObserverStuff()
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "SetObserverStuffState", 1, "_show", 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FEB56 size=36 name=?hideObserverStuff@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void hideObserverStuff()
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "SetObserverStuffState", 1, "_hide", 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FEB7A size=48 name=?setFlashObjectivesButton@@YAX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void setFlashObjectivesButton(bool state)
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "FlashObjectivesButton", 1, state ? "_show" : "_hide", 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FEBAA size=91 name=?rva00565170@@YAHH_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FEC05 size=197 name=?Rva003FEC05FadeScreenRegionToMapBlack@@YAHH_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FECCA size=52 name=?Rva003FECCASetPlayerFaction@@YAXPAPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void setPlayerFaction(const AsciiString &name)
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "SetPlayerFaction", 1, name.str(), 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FECFE size=52 name=?Rva003FECFECreateButtonFlash@@YAXPAPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void createButtonFlash(const AsciiString &name)
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "CreateButtonFlash", 1, name.str(), 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FED32 size=52 name=?Rva003FED32DeleteButtonFlash@@YAXPAPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void deleteButtonFlash(const AsciiString &name)
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "DeleteButtonFlash", 1, name.str(), 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FED66 size=117 name=?Rva003FED66MoveButtonFlash@@YAXPAPAXMM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void moveButtonFlash(const AsciiString &name, float x, float y)
{
	char xText[16];
	char yText[16];
	_snprintf(xText, 16, "%g", x);
	_snprintf(yText, 16, "%g", y);
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "MoveButtonFlash", 3, name.str(), xText, yText, 0, 0);
}
// FUNCTION: BFME2 0x003FEDDB size=52 name=?Rva003FEDDBShowButtonFlash@@YAXPAPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void showButtonFlash(const AsciiString &name)
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "ShowButtonFlash", 1, name.str(), 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FEE0F size=52 name=?hideButtonFlash@@YAXABURva003FEE0FName@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void hideButtonFlash(const AsciiString &name)
{
	g_bfmeAptWindowManager->invoke(TheRva009C1A0COwner, "HideButtonFlash", 1, name.str(), 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FEE43 size=136 name=?Rva003FEE43SetPlayerRank@@YA_NH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool setPlayerRank(int rank)
{
	static AsciiString name("APT:PlayerRank");
	UnicodeString text;
	text.format(L"%d", rank);
	g_bfmeAptWindowManager->bfmeSetText(name, text, false);
	return true;
}
// FUNCTION: BFME2 0x003FEECB size=181 name=?Rva003FEECBSetPalantirCommandPoints@@YA_NHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool setPalantirCommandPoints(int maximum, int current)
{
	static AsciiString name("APT:PalantirCommandPoints");
	UnicodeString text;
	if (maximum >= 0)
	{
		if (current >= 0)
			text.format(L"%d/%d", current, maximum);
		else
			text.format(L"%d", maximum);
	}
	else
		text = L" ";
	g_bfmeAptWindowManager->bfmeSetText(name, text, false);
	return true;
}
// FUNCTION: BFME2 0x003FEF80 size=174 name=?Rva003FEF80SetPalantirMultiplier@@YA_NM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003FF02E size=134 name=?Rva003FF02EPowerCap@@YAXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void setPowerCap(int value)
{
	static AsciiString name("APT:PlayerPowerCap");
	UnicodeString text;
	text.format(L"%d", value);
	g_bfmeAptWindowManager->bfmeSetText(name, text, false);
}
