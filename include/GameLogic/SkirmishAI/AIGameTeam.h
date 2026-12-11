// AIGameTeam.h: group of allied skirmish AI players managed by SkirmishAIManager.
// Retail allocates 0x28 bytes and constructs a map at +0x00, two vectors at +0x0C and +0x18,
// and a flag at +0x24.
#pragma once
#ifndef BFME2_AIGAMETEAM_H
#define BFME2_AIGAMETEAM_H

#include "Common/AsciiString.h"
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

// The skirmish AI's farm planner, embedded in AIBuilder at +0xB4.
class AIEconomyBuilder
{
public:
	static void DoXferFarmLibrary(Xfer *xfer);
	Bool needMoreFarms(Int *priority);	// stores the priority to request the next farm with
	AsciiString getFarmTemplateName();

	unsigned char m_unk0x00[0x14];
	Player *m_player;	// +0x14
	UnsignedInt m_farmCount;	// +0x18
	UnsignedInt m_pendingFarmCount;	// +0x1C farms requested but not yet built
	Int m_lastFarmFrame;	// +0x20 the logic frame of the last request, -1 before the first
	unsigned char m_unk0x24[0xC];
};

typedef char AIEconomyBuilderSizeCheck[(sizeof(AIEconomyBuilder) == 0x30) ? 1 : -1];

void Rva004E99F1Xfer(Xfer *xfer);

#endif
