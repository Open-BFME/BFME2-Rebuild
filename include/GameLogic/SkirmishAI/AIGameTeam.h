// AIGameTeam.h: group of allied skirmish AI players managed by SkirmishAIManager.
// Retail allocates 0x28 bytes and constructs a map at +0x00, two vectors at +0x0C and +0x18,
// and a flag at +0x24.
#pragma once
#ifndef BFME2_AIGAMETEAM_H
#define BFME2_AIGAMETEAM_H

#include "Common/GameType.h"

class Player;
class SkirmishAI;
class Xfer;

class AIGameTeam
{
public:
	SkirmishAI *getSkirmishAIForPlayer(Player *player);
	Bool hasPlayer(Player *player);
	void DoXfer(Xfer *xfer);
	void *getTargetByIndexForPlayer(int player, int index);

	unsigned char m_unk0x00[0x28];
};

typedef char AIGameTeamSizeCheck[(sizeof(AIGameTeam) == 0x28) ? 1 : -1];

class AIEconomyBuilder
{
public:
	static void DoXferFarmLibrary(Xfer *xfer);
};

void Rva004E99F1Xfer(Xfer *xfer);

#endif
