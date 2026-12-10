// AIBuildableStructure.h: a structure the skirmish AI can ask to have built. Derives
// from AIBuildable; the builder object's AI constructs it at the buildable's location.
// Target facts:
//  - Slot 15 (build) asks the builder's AI to construct the template at the location
//    slot 13 reports and remembers the new object's ID at +0x24; on failure it
//    calls failBuild.
//  - Slot 16 (canMake) refuses unless the builder exists and is idle, then asks
//    BuildAssistant::canMakeUnit and finally the legality of the location.
//  - Slot 17 is a Real getter every concrete structure answers (the placement angle).
#pragma once
#ifndef BFME2_AIBUILDABLESTRUCTURE_H
#define BFME2_AIBUILDABLESTRUCTURE_H

#include "GameLogic/SkirmishAI/AIBuildable.h"

class AIBuildableStructure : public AIBuildable
{
public:
	virtual Real vslot17() const = 0;			// slot 17, the angle the structure is placed at

	virtual Bool build(Player *player);		// whether the builder's AI accepted the construction
	virtual Int canMake(Player *player);		// a CanMakeType value, or a role value past those

	Bool rva00573B5E();					// whether the placement search finds a legal spot
};

#endif
