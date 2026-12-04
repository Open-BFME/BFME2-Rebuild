// Rva005DAAB6.h: a skirmish AI buildable that remembers a location, SIZE 0x44.
// Target facts:
//  - The constructor runs AIBuildable's, installs this class's table, clears +0x2C
//    and zeroes the four Reals at +0x30..+0x3C. The destructor restores the
//    base table and tail-calls AIBuildable's.
//  - Slot 12 transfers the base, then +0x2C, +0x30 and +0x3C.
//  - Slot 13 copies the +0x30 location into the caller's storage.
//  - Slot 16 reads the command button at +0x40.
// The map spells slot 12 differently from the base, so it is declared here under
// its own name rather than as a C++ override.
#pragma once
#ifndef BFME2_RVA005DAAB6_H
#define BFME2_RVA005DAAB6_H

#include <stddef.h>
#include "GameLogic/SkirmishAI/AIBuildable.h"

class CommandButton;
class Player;
class Xfer;

// The three coordinates the location getter writes; the map names the type.
struct Rva005DAA9ETriple : public Coord3DBase
{
};

// The map owns the slot 13 getter under this name.
class Rva005DAA9E : public AIBuildable
{
public:
	void rva005DAA9E(Rva005DAA9ETriple *location) const;

protected:
	Bool m_unk0x2C;					// +0x2C 0 at construction
	Coord3D m_location;				// +0x30
};

class Rva005DAAB6 : public Rva005DAA9E
{
public:
	virtual void Rva005DAAC1(Xfer *xfer, void *context);
	virtual Bool rva005DABD5(Player *owner);
	Int rva005DAB30(Player *player);

protected:
	Real m_angle;					// +0x3C
	const CommandButton *m_commandButton;		// +0x40
};
// SIZE 0x44
typedef char LocatedBuildableSize[(sizeof(Rva005DAAB6) == 0x44) ? 1 : -1];

#endif
