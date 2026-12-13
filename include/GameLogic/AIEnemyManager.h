// AIEnemyManager.h: the skirmish AI's ranked list of enemy players. Each entry pairs a player index with a score;
// m_currentTarget is the index of the enemy currently being attacked, or -1 for none.
#pragma once
#ifndef BFME2_AIENEMYMANAGER_H
#define BFME2_AIENEMYMANAGER_H

#include "Common/GameType.h"
#include "Common/Vector.h"

class Xfer;
class Player;

struct AIEnemyEntry
{
	Int m_playerIndex;
	Real m_score;
};

class AIEnemyManager
{
public:
	void DoXfer(Xfer *xfer);
	void buildEnemyList();
	Player *rva005A910E();

private:
	Player *m_player;						// 0x00 the player this manager picks enemies for
	_STL::vector<AIEnemyEntry> m_enemies;	// 0x04
	UnsignedInt m_unknown10;				// 0x10
	Int m_currentTarget;					// 0x14
};

#endif
