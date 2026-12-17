#pragma once
#ifndef BFME2_LIVINGWORLDBUILDINGTEMPLATE_H
#define BFME2_LIVINGWORLDBUILDINGTEMPLATE_H

#include "Common/AsciiString.h"
#include "Common/GameType.h"
#include "Common/UnicodeString.h"
#include "Common/Vector.h"

class LivingWorldBuilding;
class Rva003F1C22;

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
	UnicodeString getConstructButtonHelp(Rva003F1C22 *region) const;

	Int getBuildingType() const { return m_buildingType; }
	UnsignedByte getUnk0x08() const { return m_unk0x08; }
	BuildingNuggetView *findNugget(const AsciiString &name) const;
	void appendDisplayCommandPointBonus(UnicodeString &text) const;
	UnicodeString rva002DFE36();

private:
	UnsignedByte m_unk0x00[4];
public:
	Int m_templateID;
private:
	UnsignedByte m_unk0x08;
	UnsignedByte m_unk0x09[0xF];
public:
	AsciiString m_label;
private:
	UnsignedByte m_unk0x1C[8];
	AsciiString m_unk0x24;
	UnsignedByte m_unk0x28[4];
	Int m_buildingType; // 3 marks a farm, which shows the command point bonus
	_STL::vector<BuildingNuggetView *> m_nuggets;
};

#endif
