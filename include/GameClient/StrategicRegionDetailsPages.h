#pragma once

class Rva005E3266;

// A page of the strategic region details panel, reached through its virtual table.
class RegionDetailsPage
{
public:
	virtual void slot0();
	virtual void slot1();
	virtual void slot2();
	virtual void slot3();
	virtual void slot4();
	virtual void slot5();
	virtual void slot6();
};

struct RegionDetailsPageHolder
{
	int m_unk0x00;
	int m_unk0x04;
	RegionDetailsPage *m_page;
};

class Rva005CC4DA
{
public:
	void rva005CC4DA();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC4E5
{
public:
	void rva005CC4E5();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC4F0
{
public:
	void rva005CC4F0();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC522
{
public:
	void rva005CC522();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC52D
{
public:
	void rva005CC52D();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC538
{
public:
	void rva005CC538();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC5D3
{
public:
	void rva005CC5D3(unsigned int value);

	int m_unk0x00[3];
	unsigned int *m_target;
};

class Rva005CC5DFNamed
{
public:
	const char *name() const;
};

class Rva005CC7DCOwner
{
public:
	void rva005CC7DC();

	int m_unk0x00[2];
	Rva005E3266 *m_movieClip;
};

class Rva005E3266
{
public:
	void rva005E3266();
};


#include "Apt/AptRef.h"

class LivingWorldBuildPlot;
class Xfer;

class RegionDetailsStructuresIconSlotListener
{
public:
	virtual void DoXfer(Xfer &) = 0;
	virtual void OnRegionDetailsStructuresIconSlotLeftClicked(int) = 0;
	virtual void OnRegionDetailsStructuresIconSlotRightClicked(int) = 0;
	virtual void OnRegionDetailsStructuresIconSlotRollOut(int) = 0;
	virtual void OnRegionDetailsStructuresIconSlotRollOver(int) = 0;
	virtual void OnRegionDetailsStructuresIconSlotTypeRollOut(int) = 0;
	virtual void OnRegionDetailsStructuresIconSlotTypeRollOver(int) = 0;
};

class LivingWorldBuildPlotObserver
{
public:
	virtual void OnBuildPlotDestroyed(LivingWorldBuildPlot &) = 0;
	virtual void OnBuildPlotBuildingChanged(LivingWorldBuildPlot &) = 0;
};

namespace StrategicInGameUI {
namespace RegionDetailsStructuresPage {

class Impl
{
public:
	class Icon;

	virtual ~Impl();
	virtual void slot01();
	virtual void OnRegionFortressRollOut();
	virtual void OnRegionFortressTypeRollOver();
	virtual void OnRegionFortressTypeRollOut();

	unsigned char m_unknown[32];
	int m_pendingIconIndex;
};

class Impl::Icon : public AptRefTarget,
	public RegionDetailsStructuresIconSlotListener,
	public LivingWorldBuildPlotObserver
{
public:
	virtual void DoXfer(Xfer &);
	virtual void OnRegionDetailsStructuresIconSlotLeftClicked(int);
	virtual void OnRegionDetailsStructuresIconSlotRightClicked(int);
	virtual void OnRegionDetailsStructuresIconSlotRollOut(int);
	virtual void OnRegionDetailsStructuresIconSlotRollOver(int);
	virtual void OnRegionDetailsStructuresIconSlotTypeRollOut(int);
	virtual void OnRegionDetailsStructuresIconSlotTypeRollOver(int);

private:
	Impl *m_owner;
	int m_index;
	unsigned char m_unknown[4];
	bool m_typeHovered;
};

}
}
