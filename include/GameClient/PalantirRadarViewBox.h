// PalantirRadarViewBox.h: views of the Palantir's radar view box. The owning
// class is unconfirmed, so each view declares only the members its callers prove.
#pragma once
#ifndef BFME2_PALANTIRRADARVIEWBOX_H
#define BFME2_PALANTIRRADARVIEWBOX_H

#include "Common/AreaPolygon.h"

class Rva002D3850
{
public:
	float *GetRadarViewBoxCorner(int corner);
};

// The four corners saved by the last redraw of the radar view box.
class Rva00104195 : public Rva002D3850
{
public:
	bool rva00104195();

	char m_unk0x00[0x28];	// +0x00
	BfmeE8 m_corners[4];	// +0x28
};

class Rva001042C1Named
{
public:
	const char *name() const;
};

#endif
