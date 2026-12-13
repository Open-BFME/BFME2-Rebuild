// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005A90F9 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/AIEnemyManager.h"
#include "Common/PlayerList.h"

// FUNCTION: BFME2 0x005A90F9 size=21 name=??MRva005A90F9FloatKey@@QAEHABV0@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005A910E size=23 name=?rva005A910E@AIEnemyManager@@QAEPAVPlayer@@XZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
Player *AIEnemyManager::rva005A910E()
{
	Player *player = NULL;
	if (m_currentTarget != -1)
		player = ThePlayerList->getNthPlayer(m_currentTarget);
	return player;
}
