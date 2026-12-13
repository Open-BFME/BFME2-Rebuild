// LadderDefs.h: GameSpy ladder records (Zero Hour's LadderDefs.h, GPL-3.0-or-later: names and member order are theirs where a
// retail body agrees).
// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Target facts (code RVAs):
//  - LadderList::findLadder 0x0054D74B walks three lists at +4, +8 and +0 in that order, comparing the ladder's string at +0x28
//    and its 16-bit port at +0x2C: Zero Hour's address and port, after three strings, ints, four flags and two lists.
#pragma once
#ifndef BFME2_LADDERDEFS_H
#define BFME2_LADDERDEFS_H

#include <list>
#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"

class LadderInfo
{
public:
	LadderInfo();

	UnicodeString name;
	UnicodeString description;
	UnicodeString location;
	Int playersPerTeam;
	Int minWins;
	Int maxWins;
	Bool randomMaps;
	Bool randomFactions;
	Bool validQM;
	Bool validCustom;
	_STL::list<AsciiString> validMaps;
	_STL::list<AsciiString> validFactions;
	AsciiString cryptedPassword;
	AsciiString address;
	UnsignedShort port;
	AsciiString homepageURL;
	Bool submitReplay;
	Int index;
};

typedef _STL::list<LadderInfo *> LadderInfoList;

class LadderList
{
public:
	LadderList();
	~LadderList();

	const LadderInfo *findLadder(const AsciiString &addr, UnsignedShort port);

private:
	void loadLocalLadders();
	void checkLadder(AsciiString fname, Int index);

	LadderInfoList m_localLadders;
	LadderInfoList m_specialLadders;
	LadderInfoList m_standardLadders;
};

extern LadderList *TheLadderList;

#endif
