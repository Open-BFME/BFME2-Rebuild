// AptSkirmishStats.h: the statistics table the skirmish screen embeds (the map spells most of its rows Rva005C1A36).
//
// Target facts (retail game.dat, RVAs): constructor 0x005C19B6 (the callback host, then the screen's mode; not declared
// here until it is written), destructor 0x005C1A36. SIZE 0x30: AptStats and one dword.
#pragma once
#ifndef BFME2_APTSKIRMISHSTATS_H
#define BFME2_APTSKIRMISHSTATS_H

#include "GameClient/AptStats.h"

class UnicodeString;

class Rva005C1A36 : public AptStats
{
public:
	virtual ~Rva005C1A36();							// 0x005C1A36

	virtual void statsSlot1();						// slot 1, 0x005C1A8D
	virtual void statsSlot2();						// slot 2, 0x005C1AE4

	void rva005C1ABA(const UnicodeString &);		// 0x005C1ABA: takes the current profile name

private:
	int m_x2C;										// +0x2C
};
typedef char AptSkirmishStatsSizeCheck[sizeof(Rva005C1A36) == 0x30 ? 1 : -1];

#endif
