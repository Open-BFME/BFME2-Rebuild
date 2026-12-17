// AIWallBuilder.h: the skirmish AI's wall planner. Only the owning player at +0x08 is placed so far.
#pragma once
#ifndef BFME2_AIWALLBUILDER_H
#define BFME2_AIWALLBUILDER_H

#include "Common/GameType.h"

class AIWall;
class Player;

class AIWallBuilder
{
public:
	// Whether the player's skirmish brain has reached a build phase past the first.
	UnsignedByte canBuildAnyWall();
	Real rva004E98B4(AIWall *wall);

private:
	UnsignedByte m_unk0x00[8];
	Player *m_player;	// 0x08
};

#endif
