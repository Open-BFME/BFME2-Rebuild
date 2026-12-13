// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005D2006 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/ThingFactory.h"
#include "Common/ThingTemplate.h"
#include "GameClient/Image.h"
#include "GameLogic/LivingWorldArmy.h"
#include "GameLogic/LivingWorldLogic.h"
#include "GameLogic/LivingWorldPlayer.h"

// FUNCTION: BFME2 0x005D2006 size=15 name=?OnMouseoverRegionChanged@HeroArmySelectionHandler@StrategicInGameUI@@UAEXAAVMouseoverRegionTracker@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D20C1 size=36 name=?rva005D20C1@Rva005D20C1@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D20E5 size=44 name=?rva005D20E5@Rva005D20E5@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D232D size=40 name=?GetSelectionPortrait@StrategicInGameUI@@YAPBVImage@@PAURva005D232DIn@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005D2355 size=102 name=?GetSelectionPortrait@StrategicInGameUI@@YAPBVImage@@PAURva005D2355In@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
const Image *StrategicInGameUI::GetSelectionPortrait(LivingWorldArmy *army)
{
	const AsciiString &heroName = army->m_heroTemplateName;
	if (!heroName.isEmpty())
	{
		const ThingTemplate *hero = TheThingFactory->findTemplate(heroName);
		if (hero != NULL)
			return const_cast<ThingTemplate *>(hero)->getSelectedPortraitImage();
	}
	int playerID = army->m_ownerPlayerID;
	LivingWorldPlayer *player = TheLivingWorldLogic->findPlayer(playerID, NULL);
	if (player != NULL)
	{
		const AsciiString &portrait = player->m_template->m_armyPortrait;
		if (!portrait.isEmpty())
			return TheMappedImageCollection->findImageByName(portrait);
	}
	return NULL;
}

// FUNCTION: BFME2 0x005D23BB size=67 name=?GetSelectionPortrait@StrategicInGameUI@@YAPBVImage@@PBURva005D23BBSelection@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
