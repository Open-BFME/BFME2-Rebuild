#pragma once

#include "Common/Coord3D.h"
#include "GameLogic/PartitionFilter.h"

// Rejects candidates inside the current speech wave's inner radius.
class Rva004ACDACFilter : public PartitionFilter
{
public:
	Rva004ACDACFilter(const Coord3D *centre, Real radius)
		: m_radius(radius), m_centre(centre) {}
	virtual bool allow(Object *object);

private:
	Real m_radius;
	const Coord3D *m_centre;
};

typedef char RousingSpeechRadiusFilterSize[(sizeof(Rva004ACDACFilter) == 16) ? 1 : -1];
