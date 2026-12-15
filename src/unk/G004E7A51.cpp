// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004E7A51 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x004E7A51 size=19 name=?Rva004E7A51@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "Common/Player.h"
#include "Common/PlayerList.h"

Int Rva004E7A51()
{
	Player *player = ThePlayerList->getLocalPlayer();
	if (player != NULL)
		return player->getPlayerIndex();
	return 0;
}
// FUNCTION: BFME2 0x004E7A76 size=15 name=?rva004E7A76@Rva004E7A76@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
