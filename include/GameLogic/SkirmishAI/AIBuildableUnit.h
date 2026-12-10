// AIBuildableUnit.h: a unit the skirmish AI can ask to have built. Derives from
// AIBuildable; the constructor takes the unit's template id.
#pragma once
#ifndef BFME2_AIBUILDABLEUNIT_H
#define BFME2_AIBUILDABLEUNIT_H

#include "GameLogic/SkirmishAI/AIBuildable.h"

enum CanMakeType;

class AIBuildableUnit : public AIBuildable
{
public:
	AIBuildableUnit(Int templateId);
	virtual Coord3D getLocation() const;
	virtual Bool vslot14() const;
	virtual Bool vslot15(Int);
	virtual Int vslot16(Int);

	virtual CanMakeType canMake(Player *player);	// whether the builder can produce the unit now
	Real rva005DAEDF(Player *player);	// what the unit costs this player
	Real rva005DAF59(Player *player);	// how long the unit takes this player to build

protected:
	Coord3D m_location;				// +0x2C
	Int m_unk0x38;					// +0x38
	Int m_unk0x3C;					// +0x3C
	Int m_templateId;				// +0x40
};

#endif
