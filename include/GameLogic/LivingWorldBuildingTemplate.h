#pragma once
#ifndef BFME2_LIVINGWORLDBUILDINGTEMPLATE_H
#define BFME2_LIVINGWORLDBUILDINGTEMPLATE_H

#include "Common/AsciiString.h"
#include "Common/GameType.h"
#include "Common/UnicodeString.h"
#include "Common/Vector.h"

class LivingWorldBuilding;

// A building nugget as listed by a building template. Slot 1 creates the
// per-building copy, slot 2 returns the nugget type name.
class BuildingNuggetView
{
public:
	virtual ~BuildingNuggetView();
	virtual BuildingNuggetView *createForBuilding(LivingWorldBuilding *building) const = 0;
	virtual AsciiString getName() const = 0;

	// The IncreaseCommandPoints nugget keeps its bonus here.
	Int getCommandPoints() const { return m_commandPoints; }

private:
	UnsignedByte m_unk0x04[8];
	Int m_commandPoints;
};

class LivingWorldBuildingTemplate
{
public:
	Int getBuildingType() const { return m_buildingType; }
	BuildingNuggetView *findNugget(const AsciiString &name) const;
	void appendDisplayCommandPointBonus(UnicodeString &text) const;

private:
	UnsignedByte m_unk0x00[0x2C];
	Int m_buildingType; // 3 marks a farm, which shows the command point bonus
	_STL::vector<BuildingNuggetView *> m_nuggets;
};

#endif
