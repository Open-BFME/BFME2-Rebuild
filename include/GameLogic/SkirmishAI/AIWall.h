// AIWall.h: one wall the skirmish AI plans from the map's wall pieces, SIZE 0x4C (AIWallBuilder::loadWallLibrary
// allocates that many bytes). The constructor takes the wall's name key, sets both build states to 0 and both
// indices to -1, and numbers the wall from a running counter. The positions are the wall's pieces; init sorts them
// by their order and picks the middle one as the gate's place, from which the wall is built outwards on both sides.
#pragma once
#ifndef BFME2_AIWALL_H
#define BFME2_AIWALL_H

#include <stddef.h>
#include <vector>
#include "Common/GameType.h"
#include "GameLogic/SkirmishAI/AIWallHelpers.h"

class Player;
class PolygonTrigger;
class Rva005970ED;

// Return type of calcGatePosition; the name is the ledger's.
struct WallPositionValue
{
	WallPositionValue(Real ax, Real ay, Real az) : x(ax), y(ay), z(az) {}

	Real x;
	Real y;
	Real z;
};

// How often objects of one player have entered the wall's trigger areas.
struct WallTriggerCount
{
	Int m_playerIndex;
	Int m_count;
};

class AIWall
{
public:
	Int rva004EACB3(const Player *player) const;	// how often the player's enemies have entered the trigger areas
	WallPositionValue calcGatePosition();
	void updateState(Bool left);	// advances the left or the right side

	unsigned char m_unk0x00[0x4];
	Rva004EBE74Item *m_selected;	// +0x04 the middle piece, where the gate goes
	std::vector<Rva004EBE74Item *> m_positions;	// +0x08
	Rva005970ED *m_gateUpgrade;	// +0x14
	Player *m_owner;	// +0x18
	std::vector<PolygonTrigger *> m_triggers;	// +0x1C
	std::vector<WallTriggerCount> m_triggerCounts;	// +0x28
	Int m_leftState;	// +0x34
	Int m_leftIndex;	// +0x38 the piece being built on the left
	Int m_rightState;	// +0x3C
	Int m_rightIndex;	// +0x40 the piece being built on the right
	UnsignedInt m_id;	// +0x44
	NameKeyType m_name;	// +0x48
};
typedef char AIWallSize[(sizeof(AIWall) == 0x4C) ? 1 : -1];
typedef char AIWallPositionsOffset[(offsetof(AIWall, m_positions) == 0x08) ? 1 : -1];
typedef char AIWallLeftStateOffset[(offsetof(AIWall, m_leftState) == 0x34) ? 1 : -1];

#endif
