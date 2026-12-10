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
	Int getBonusKind() const { return m_bonusKind; }

private:
	UnsignedByte m_unk0x04[4];
	Int m_bonusKind;
	Int m_commandPoints;
};

class LivingWorldBuildingTemplate
{
public:
	Int getBuildingType() const { return m_buildingType; }
	UnsignedByte getUnk0x08() const { return m_unk0x08; }
	BuildingNuggetView *findNugget(const AsciiString &name) const;
	void appendDisplayCommandPointBonus(UnicodeString &text) const;

private:
	UnsignedByte m_unk0x00[8];
	UnsignedByte m_unk0x08;
	UnsignedByte m_unk0x09[0x23];
	Int m_buildingType; // 3 marks a farm, which shows the command point bonus
	_STL::vector<BuildingNuggetView *> m_nuggets;
};

#endif
