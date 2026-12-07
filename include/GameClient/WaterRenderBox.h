// WaterRenderBox.h: the lazily computed bounds of a water surface.
// Target facts: the water render object's draw loop requests the box. The owner
// caches it behind a validity flag and reads it from a source object that reaches
// its virtual base through a vbtable pointer. The virtual base's third slot
// returns an integer height and its fourth fills a region; a small forwarder calls
// the fourth slot and returns its argument. Type and member names are
// descriptive except where the ledger fixes them; unknown bytes stay opaque.
#pragma once
#ifndef BFME2_WATERRENDERBOX_H
#define BFME2_WATERRENDERBOX_H

#include "Common/Region2D.h"
#include "WWMath/Vector3.h"

struct WaterRenderBox
{
	Vector3 Center;
	Vector3 Extent;
};

class Rva0007E02A
{
public:
	virtual void reservedSlot0() = 0;
	virtual void reservedSlot1() = 0;
	virtual Int getSurfaceHeight() = 0;
	virtual void getSurfaceRegion(Region2D *region) = 0;

	void *rva0007E02A(void *region);
};

class WaterSurfaceSourcePrefix
{
private:
	char m_unknown00[0x18];
};

class WaterSurfaceSource : public WaterSurfaceSourcePrefix, public virtual Rva0007E02A
{
};

class Rva0007E6F6
{
public:
	const WaterRenderBox &rva0007E6F6();

private:
	char m_unknown00[0x0C];
	WaterSurfaceSource *m_source;
	char m_unknown10[0x10];
	Bool m_isBoxValid;
	WaterRenderBox m_box;
};

#endif
