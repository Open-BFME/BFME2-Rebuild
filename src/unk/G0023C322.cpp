// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0023C322 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/GlobalData.h"
#include "Common/OptionPreferences.h"
#include "GameClient/GameClient.h"

// FUNCTION: BFME2 0x0023C322 size=164 name=?rva0023C322@Rva0023C322@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void GameClient::acceptDisplayMode()
{
	m_unk0xC8[2] = false;

	OptionPreferences pref;
	AsciiString prefString;
	prefString.format("%d %d", TheWritableGlobalData->m_xResolution, TheWritableGlobalData->m_yResolution);
	pref["Resolution"] = prefString;
	pref.write();
}
