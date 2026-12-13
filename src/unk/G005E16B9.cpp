// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005E16B9 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/StrategicBuildingButtons.h"
#include "GameClient/InGameSimpleHelp.h"
#include "GameClient/GameText.h"
#include "GameClient/Image.h"

// FUNCTION: BFME2 0x005E16B9 size=33 name=?GetImage@Rva005E16B9@@QAEPBVImage@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
const Image *Rva005E16B9::GetImage()
{
	if (!m_imageName.isEmpty())
		return TheMappedImageCollection->findImageByName(m_imageName);
	return 0;
}

// FUNCTION: BFME2 0x005E1753 size=251 name=?CreateHelp@StandardCommandButtonSettings@StrategicHUD@@QBE?AUTreeHintRef00217D4C@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
TreeHintRef00217D4C StrategicHUD::StandardCommandButtonSettings::CreateHelp() const
{
	UnicodeString title;
	if (!m_titleKey.isEmpty())
		title = TheGameText->fetch(m_titleKey);
	UnicodeString text;
	if (!m_textKey.isEmpty())
		text = TheGameText->fetch(m_textKey);
	InGameSimpleHelp *help = new InGameSimpleHelp(title, text);
	AptRefTarget *target = help;
	AptContentLoadedCallback *content = static_cast<AptContentLoadedCallback *>(target);
	return TreeHintRef00217D4C(content);
}
