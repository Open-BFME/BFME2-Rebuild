// AIWallHelpers.h: small helper records used by the skirmish AI's wall and economy builders.
#pragma once
#ifndef BFME2_AIWALLHELPERS_H
#define BFME2_AIWALLHELPERS_H

#include "Common/GameType.h"
#include "GameLogic/SkirmishAI/AIBuildable.h"

// One piece of a planned wall (AIWall's positions), built like any other buildable.
struct Rva004EBE74Item : public AIBuildable
{
	UnsignedInt getOrder() const { return m_order; }
	Int getState() const { return m_unk0x10; }
	ObjectID getBuiltObjectID() const { return static_cast<ObjectID>(m_unk0x24); }

	unsigned char m_unk0x2C[0x20];
	ObjectID m_startNode;	// +0x4C the finished neighbour this piece is built from
	UnsignedInt m_order;	// +0x50 the piece's place along the wall
};

struct Rva004EBE74Cmp
{
	Bool operator()(const Rva004EBE74Item *a, const Rva004EBE74Item *b) const;
};

struct Rva004EABB9
{
	unsigned char m_unk0x00[0x34];
	Int m_first;
	Int m_unk0x38;
	Int m_second;

	Bool rva004EABB9();
};

struct AIValueSlot
{
	Int m_unk0x00;
	Real m_value;
};

struct Rva004EAC8C
{
	Int m_unk0x00;
	AIValueSlot *m_primary;
	AIValueSlot **m_begin;
	AIValueSlot **m_end;

	void rva004EAC8C(Real value);
};

#endif
