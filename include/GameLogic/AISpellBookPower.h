// AISpellBookPower.h: the skirmish AI's spell book powers.
// Target facts: the shared base occupies 0x28 bytes (its constructor installs the table and the derived constructors
// place their first member at +0x28) and has seven virtual slots; slot 6 is the activation test each power overrides.
// The base keeps the name the ledger gives its methods. Only the members that callers need are declared.
#pragma once
#include "Common/Coord3D.h"
#include "Common/GameType.h"

class Object;
class CommandButton;
class Xfer;

class Rva005EE816
{
public:
	virtual ~Rva005EE816();						// slot 0
	virtual void DoXfer(Xfer &xfer);			// slot 1
	virtual void unknownSlot2();				// slot 2
	virtual void unknownSlot3();				// slot 3
	virtual void unknownSlot4();				// slot 4
	virtual void activate(Object *object);		// slot 5
	virtual bool shouldActivate(Object *object) = 0;	// slot 6

	bool checkTargetLocation(Object *source, const Coord3D *position);
	bool rva005EE8DD(const Coord3D *position, Object *object);
	// A random unit vector on the ground plane.
	void getRandomDirection(Coord3D *direction);
	// Counts the largest cluster of allied archers around the four diagonal points at the power's range from the object.
	UnsignedInt rva005D91D2(Object *object);

	unsigned char m_unk0x04[4];
	const CommandButton *m_commandButton;
	unsigned char m_unk0x0C[8];
	Real m_range;					// +0x14
	Bool m_unk0x18;
	Bool m_allowSearch;
	Bool m_avoidStructures;
	Coord3D m_target;
};
// SIZE 0x28

// Fires when the object has no victim and allied archers cluster around it.
class Rva005D91AB : public Rva005EE816
{
public:
	virtual bool shouldActivate(Object *object);
};
// SIZE 0x28

// Reveals the shroud near one of a list of waypoints.
class AISpellBookShroudReveal : public Rva005EE816
{
public:
	virtual bool shouldActivate(Object *object);

	Int m_waypointCount;				// +0x28
	UnsignedInt m_waypointIDs[8];		// +0x2C
};
// SIZE 0x4C
