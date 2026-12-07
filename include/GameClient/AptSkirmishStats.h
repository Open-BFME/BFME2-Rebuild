// AptSkirmishStats.h: the statistics table the skirmish screen embeds (the map spells most of its rows Rva005C1A36).
//
// Target facts (retail game.dat, RVAs): constructor 0x005C19B6 (the callback host, then the screen's mode; not declared
// here until it is written), destructor 0x005C1A36. SIZE 0x30: AptStats and one dword.
#pragma once
#ifndef BFME2_APTSKIRMISHSTATS_H
#define BFME2_APTSKIRMISHSTATS_H

#include "GameClient/AptStats.h"

class UnicodeString;
class ProfilePreferences;
class Rva00559AC1;

// What the table embeds as its +0x2C member: a 0x1C-byte host that owns the
// profile preferences the table reads.
class AptStatsHost
{
public:
	virtual ~AptStatsHost();
	virtual void attach(AptStats *stats);			// slot 1
	virtual ProfilePreferences *getPreferences();	// slot 2

	Rva00559AC1 *m_rankPoints;						// +0x04: the rank threshold table (points per rank)
};

class Rva005C1A36 : public AptStats
{
public:
	virtual ~Rva005C1A36();							// 0x005C1A36

	virtual Rva00559AC1 *statsSlot1();				// slot 1: the host's rank thresholds, else the default table
	virtual int statsSlot2(int side);				// slot 2: the profile's points for the side

	void rva005C1ABA(const UnicodeString &);		// 0x005C1ABA: takes the current profile name

private:
	AptStatsHost *m_host;							// +0x2C
};
typedef char AptSkirmishStatsSizeCheck[sizeof(Rva005C1A36) == 0x30 ? 1 : -1];

#endif
