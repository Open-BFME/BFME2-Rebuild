// RankInfo.h: one rank definition of the rank table (an Overridable, 0x44 bytes).
// Target facts: ctor 0x0020010B stores Overridable's fields and the table 0x00BE26E0, nulls the UnicodeString at +0x10 (its unwind funclets call the wide releaseBuffer fold 0x005B804E), constructs the
// vector at +0x38, sets seven words at +0x18..+0x30 to -1 and +0x14 / +0x34 to 0. The destructor 0x00200236 frees the vector storage
// (direct `call _free`), releases the string and runs ~Overridable. The member names come from friend_parseRankDefinition
// 0x0020038E owns the INI fields.
#pragma once
#ifndef BFME2_RANKINFO_H
#define BFME2_RANKINFO_H

#include <vector>
#include "Common/GameType.h"
#include "Common/UnicodeString.h"
#include "Common/Overridable.h"
#include "Common/AsciiString.h"

class RankInfo : public Overridable
{
public:
	RankInfo();
	RankInfo *getFinalRankInfo() { Overridable *final = friend_getFinalOverride(); return static_cast<RankInfo *>(final); }
	Int getFactionValue(const AsciiString &faction);	// 0x00200157: the per-faction word (+0x1C Men, +0x20 Elves, +0x24 Dwarves, +0x28 Isengard, +0x2C Mordor, +0x30 Wild) when set, else +0x14; +0x18 first while the game logic query holds
	// ~RankInfo 0x00200236 is the implicit destructor: retail's body does not reset the vtable pointer.

	UnicodeString m_rankName;										// +0x10
	Int m_skillPointsDefault;												// +0x14 (0)
	Int m_skillPointsCampaign;												// +0x18 .. +0x30: seven words, all -1 after construction
	Int m_skillPointsMen;
	Int m_skillPointsElves;
	Int m_skillPointsDwarves;
	Int m_skillPointsIsengard;
	Int m_skillPointsMordor;
	Int m_skillPointsWild;
	Int m_sciencePurchasePointsGranted;							// +0x34 (0): Player::grantRankBonuses 0x002AD7E9 adds it to the score keeper; SciencePurchasePointTracker::resetRank 0x0038028B to the points
	std::vector<Int> m_sciencesGranted;							// +0x38 the ScienceType list: Player::grantRankBonuses 0x002AD7E9 and Player::rva002AE252 hand each to addScience
};
// SIZE 0x44
typedef char RankInfo_size[(sizeof(RankInfo) == 0x44) ? 1 : -1];

#endif
