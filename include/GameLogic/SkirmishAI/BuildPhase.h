// BuildPhase.h: one phase of a computer player's build list, SIZE 0x18. It
// holds the structures to build once the owning brain reaches the phase.
#pragma once
#ifndef BFME2_BUILDPHASE_H
#define BFME2_BUILDPHASE_H

#include <stddef.h>
#include <vector>
#include "Common/GameType.h"
#include "GameLogic/SkirmishAI/AIBuildable.h"

class Player;

// The ledger names the owner of the finished test only by address.
class Rva004E9378 : public AIBuildable
{
public:
	bool rva004E9378();	// true when the state vslot7 stores is 2 or 3
};

// A structure on a phase's list. The name is the ledger's placeholder.
class Rva005AD9C0Hit : public Rva004E9378
{
public:
	Int getState() const { return m_unk0x10; }
	void setPriorityCache(Real priority) { m_unk0x04 = priority; }
	void clearUnk0x08() { m_unk0x08 = INVALID_ID; }
	const AsciiString &getTemplateName() const { return m_templateName; }

	unsigned char m_unk0x2C[0x28];
	Bool m_unk0x54;				// +0x54 1 at construction
	UnsignedInt m_retryFrame;		// +0x58 set when the state becomes 3
	UnsignedInt m_registerCount;		// +0x5C registerWithBuilder increments it
};
typedef char BuildPhaseStructureSize[(sizeof(Rva005AD9C0Hit) == 0x60) ? 1 : -1];

class BuildPhase
{
public:
	void rva005DCC60();	// registers the idle structures with the builder
	void update();

protected:
	typedef _STL::vector<Rva005AD9C0Hit *> BuildableList;

	Bool m_done;				// +0x00 every structure flagged at +0x54 has finished
	Bool m_registered;			// +0x01
	Bool m_prioritiesCached;		// +0x02
	BuildableList m_buildables;		// +0x04
	Int m_phase;				// +0x10 compared with SkirmishAI::m_phase
	Player *m_player;			// +0x14
};
typedef char BuildPhaseSize[(sizeof(BuildPhase) == 0x18) ? 1 : -1];

// The ledger names this member of the same object under a second class.
class Rva005DCE08 : public BuildPhase
{
public:
	Rva005AD9C0Hit *rva005DCC86(void *thingName);	// the last unfinished structure that offers the thing
};

#endif
