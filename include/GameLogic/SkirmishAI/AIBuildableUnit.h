// AIBuildableUnit.h: a unit the skirmish AI can ask to have built. Derives from
// AIBuildable; the constructor takes the unit's template id.
#pragma once
#ifndef BFME2_AIBUILDABLEUNIT_H
#define BFME2_AIBUILDABLEUNIT_H

#include "GameLogic/SkirmishAI/AIBuildable.h"

class AIBuildableUnit : public AIBuildable
{
public:
	AIBuildableUnit(Int templateId);
	virtual Coord3D getLocation() const;
	virtual Bool vslot14() const;
	virtual Bool vslot15(Int);
	virtual Int vslot16(Int);

protected:
	Coord3D m_location;				// +0x2C
	Int m_unk0x38;					// +0x38
	Int m_unk0x3C;					// +0x3C
	Int m_templateId;				// +0x40
};

#endif
