// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003FE881 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Apt/AptCallbackOwner.h"
#include "GameClient/AptPlayer.h"
#include "GameClient/RadarWindowOverrideSource.h"

// FUNCTION: BFME2 0x003FE881 size=10 name=?setUiCallbackOwner@@YAXPAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void setUiCallbackOwner(void *owner)
{
	g_aptCallbackOwner = owner;
}

// FUNCTION: BFME2 0x003FE88B size=48 name=?enablePlayerMagicButton@@YAX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void enablePlayerMagicButton(bool enable)
{
	g_bfmeAptWindowManager->invoke(g_aptCallbackOwner, "EnablePlayerMagicButton", 1, enable ? "1" : "0", 0, 0, 0, 0);
}

// FUNCTION: BFME2 0x003FE8BB size=48 name=?highlightPlayerMagicButton@@YAX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void highlightPlayerMagicButton(bool highlight)
{
	g_bfmeAptWindowManager->invoke(g_aptCallbackOwner, "HighlightPlayerMagicButton", 1, highlight ? "1" : "0", 0, 0, 0, 0);
}

// FUNCTION: BFME2 0x003FE8EB size=57 name=?setHideScroll@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void setHideScroll()
{
	g_bfmeAptWindowManager->invoke(g_aptCallbackOwner, "HideScroll", 1, theRadarWindowOverrideSource->isScrollShown() ? "0" : "1", 0, 0, 0, 0);
}
// FUNCTION: BFME2 0x003FE924 size=48 name=?setPlayerButtonsState@@YAX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void setPlayerButtonsState(bool ring)
{
	g_bfmeAptWindowManager->invoke(g_aptCallbackOwner, "SetPlayerButtonsState", 1, ring ? "_ring" : "_evenstar", 0, 0, 0, 0);
}

