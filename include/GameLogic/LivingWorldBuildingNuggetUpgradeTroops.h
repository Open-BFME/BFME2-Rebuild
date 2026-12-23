// LivingWorldBuildingNuggetUpgradeTroops.h: the living-world building nugget that upgrades troops.
// Target facts: the nugget is 0x24 bytes. Its primary base ends at 0x0C. The secondary base at
// +0x0C is 0x18 bytes: its vtable, 0x10 bytes this view leaves opaque, and the used-charge count
// at +0x14. Slot 0 of that vtable returns the charge limit.
#pragma once
#ifndef BFME2_LIVINGWORLDBUILDINGNUGGETUPGRADETROOPS_H
#define BFME2_LIVINGWORLDBUILDINGNUGGETUPGRADETROOPS_H

#include "Common/AsciiString.h"
#include "Common/Snapshot.h"
#include "Common/Xfer.h"

class ArmySummaryEntry;
class BuildingNuggetView;
class LivingWorldBuilding;

// The nugget's secondary base: counts the upgrade charges used against a limit.
class UpgradeTroopsCounter
{
public:
	virtual Int getLimit() const = 0;
	virtual Bool canUpgrade(ArmySummaryEntry *entry);
	virtual Int getRemaining();
	virtual void markForUpgrade(ArmySummaryEntry *entry);
	virtual void cancelUpgrade(ArmySummaryEntry *entry);

	UnsignedByte m_unknown04[0x10];
	Int m_count;
};

class Rva005C47C4 : public UpgradeTroopsCounter
{
public:
	void increment(Int unused);
};

class Rva005C47DC : public UpgradeTroopsCounter
{
public:
	void rva005C47DC(Int unused);
};

class Rva005C4941 : public UpgradeTroopsCounter
{
public:
	Int rva005C4941();
};

class Rva005C494DDwordClearer : public UpgradeTroopsCounter
{
public:
	void clear();
};

// The nugget's primary base.
class Rva004CE6E4 : public Snapshot
{
public:
	virtual ~Rva004CE6E4();
	void rva004CE6E4(Xfer *xfer);

protected:
	virtual void loadPostProcess();
	virtual void xfer(Xfer *xfer);

public:
	LivingWorldBuilding *m_building;			// +0x04
	const BuildingNuggetView *m_nuggetTemplate;	// +0x08
};

class Rva005C4808 : public Rva004CE6E4, public UpgradeTroopsCounter
{
public:
	void rva005C4808(Xfer *xfer);
};

class Rva005C4986 : public Rva004CE6E4, public UpgradeTroopsCounter
{
public:
	Rva005C4986(UnsignedInt id, UnsignedInt settings);
	virtual Int getLimit() const;

protected:
	virtual const char *GetSnapshotName() const;
};

class Rva005C4A1D
{
public:
	virtual AsciiString rva005C4A1D() const;
};

class Rva005C4A39Factory
{
public:
	Rva005C4986 *create(UnsignedInt id);
};

#endif
