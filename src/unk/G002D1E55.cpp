// cl: /O1 /EHs /EHc-
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002D1E55 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/AptCampaignReview.h"
#include "GameClient/AptDisconnectScreen.h"
#include "GameClient/AptLanLobby.h"
#include "GameClient/AptCampaignMenu.h"
#include "GameClient/AptSaveLoad.h"
#include "GameClient/AptCreateAHero.h"
#include "GameClient/AptInGameChat.h"
#include "GameClient/AptMainMenu.h"
#include "GameClient/AptPlayerStatus.h"
#include "GameClient/AptOnlineShell.h"
#include "GameClient/AptOptions.h"
#include "GameClient/AptQuitMenu.h"
#include "GameClient/AptScoreScreen.h"
#include "GameClient/AptStrategicPlayerStatus.h"
#include "GameClient/AptSkirmish.h"
#include "GameClient/AptTimeLine.h"

extern int g_skirmishMode;

// FUNCTION: BFME2 0x002D1E55 size=58 name=?Rva002D1E55Create@@YGPAVRva0051268C@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
_bfme_AptGameWindow *__stdcall createAptGameWindow(GameWindowCreationData *window)
{
	return new _bfme_AptGameWindow(window);
}
// FUNCTION: BFME2 0x002D1E8F size=58 name=?Rva002D1E8FCreate@@YGPAVRva00512AC8@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
GameWindow *__stdcall createAptCampaignReviewWindow(GameWindowCreationData *creationData)
{
	return new AptCampaignReview(creationData);
}

// FUNCTION: BFME2 0x002D1EC9 size=58 name=?createAptScreenObjectives@@YGPAXPAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void *__stdcall createAptScreenObjectives(void *window)
{
	return new AptDisconnectScreen(window);
}
// FUNCTION: BFME2 0x002D1F03 size=58 name=?Rva002D1F03Create@@YGPAVRva005142B0@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptCreateAHero *__stdcall createAptCreateAHero(GameWindowCreationData *window)
{
	return new AptCreateAHero(window);
}
// FUNCTION: BFME2 0x002D1F3D size=58 name=?Rva002D1F3DCreate@@YGPAVRva004E8B38@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptInGameChat *__stdcall createAptInGameChat(GameWindowCreationData *window)
{
	return new AptInGameChat(window);
}
// FUNCTION: BFME2 0x002D1F77 size=58 name=?Rva002D1F77Create@@YGPAVAptLanLobby@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptLanLobby *__stdcall Rva002D1F77Create(void *window)
{
	return new AptLanLobby(window);
}
// FUNCTION: BFME2 0x002D1FB1 size=58 name=?Rva002D1FB1Create@@YGPAVRva00516211@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptMainMenu *__stdcall createAptMainMenu(GameWindowCreationData *window)
{
	return new AptMainMenu(window);
}
// FUNCTION: BFME2 0x002D1FEB size=58 name=?Rva002D1FEBCreate@@YGPAVRva004E4A45@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptPlayerStatus *__stdcall createAptPlayerStatus(GameWindowCreationData *window)
{
	return new AptPlayerStatus(window);
}
// FUNCTION: BFME2 0x002D2025 size=58 name=?Rva002D2025Create@@YGPAVRva005173F8@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptOnlineShell *__stdcall createAptOnlineShell(GameWindowCreationData *window)
{
	return new AptOnlineShell(window);
}
// FUNCTION: BFME2 0x002D205F size=58 name=?Rva002D205FCreate@@YGPAVRva0051A78E@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptOptions *__stdcall createAptOptions(GameWindowCreationData *window)
{
	return new AptOptions(window);
}
// FUNCTION: BFME2 0x002D2099 size=58 name=?Rva002D2099Create@@YGPAVRva0051BADF@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptQuitMenu *__stdcall createAptQuitMenu(GameWindowCreationData *window)
{
	return new AptQuitMenu(window);
}
// FUNCTION: BFME2 0x002D20D3 size=58 name=?createAptScreenQuickMatchMenu@@YGPAXPAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void *__stdcall createAptScreenQuickMatchMenu(void *window)
{
	return new AptSaveLoad(window);
}
// FUNCTION: BFME2 0x002D210D size=58 name=?Rva002D210DCreate@@YGPAVRva0051D1E6@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptScoreScreen *__stdcall createAptScoreScreen(GameWindowCreationData *window)
{
	return new AptScoreScreen(window);
}
// FUNCTION: BFME2 0x002D2147 size=58 name=?Rva002D2147Create@@YGPAVRva005202C8@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptTimeLine *__stdcall createAptTimeLine(GameWindowCreationData *window)
{
	return new AptTimeLine(window);
}
// FUNCTION: BFME2 0x002D2181 size=58 name=?Rva002D2181Create@@YGPAVAptCampaignMenu@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptCampaignMenu *__stdcall Rva002D2181Create(void *window)
{
	return new AptCampaignMenu(window);
}
// FUNCTION: BFME2 0x002D21BB size=64 name=?Rva002D21BBCreate@@YGPAVAptSkirmish@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptSkirmish *__stdcall createAptSkirmish(GameWindowCreationData *window)
{
	return new AptSkirmish(window, g_skirmishMode);
}
// FUNCTION: BFME2 0x002D21FB size=58 name=?Rva002D21FBCreate@@YGPAVRva00523825@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AptStrategicPlayerStatus *__stdcall createAptStrategicPlayerStatus(GameWindowCreationData *window)
{
	return new AptStrategicPlayerStatus(window);
}
