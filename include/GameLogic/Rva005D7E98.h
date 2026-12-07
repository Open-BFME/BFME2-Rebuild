// Rva005D7E98.h: a record that collects the map's start waypoints. Only the
// fields its collector touches are named: the count at +0x28 and the table of
// waypoint ids at +0x2C, one per start slot.
#pragma once
#ifndef BFME2_RVA005D7E98_H
#define BFME2_RVA005D7E98_H

class Rva005D7E98
{
public:
	void rva005D7E98();

private:
	enum { MAX_START_SLOTS = 8 };

	int m_unknown00[10];
	int m_numStartSpots;
	unsigned int m_startWaypointIds[MAX_START_SLOTS];
};

#endif
