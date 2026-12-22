// PersistentStorageDefs.h: the player statistics record GameSpy's persistent storage hands the lobby (Zero Hour's PSPlayerStats
// by role, GPL-3.0-or-later; the layout is retail's).
// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Target facts (code RVAs): SIZE 0x548: GameSpyInfo's constructor 0x00385FE1 builds one at +0x84 through 0x0055621F (its argument
// is 0) and its reset 0x00385D25 clears it through 0x00552CB8.
#pragma once
#ifndef BFME2_PERSISTENTSTORAGEDEFS_H
#define BFME2_PERSISTENTSTORAGEDEFS_H

#include <map>
#include <string>
#include "Common/GameType.h"

class Xfer;
class PSPlayerStats;

class Rva00553E47StatsCore
{
public:
	virtual void reset();
	virtual void xferSummary(Xfer *xfer);
	virtual void xferDetails(Xfer *xfer);
	virtual void incorporateCore(const Rva00553E47StatsCore *stats);

protected:
	friend class PSPlayerStats;
	typedef _STL::map<unsigned char, short> ShortStats;
	typedef _STL::map<unsigned char, float> FloatStats;

private:
	ShortStats m_shortStats[6];
	ShortStats m_shortStatGroups[2][6];
	FloatStats m_floatStats[8];
	unsigned int m_totals[2];
	unsigned short m_counts[5];
	Int m_profileID;
};
typedef char StatsCoreSize[(sizeof(Rva00553E47StatsCore) == 0x154) ? 1 : -1];

class Rva003844D7 : public Rva00553E47StatsCore
{
public:
	virtual void reset();
	virtual void xferDetails(Xfer *xfer);
	virtual void incorporateOpenPlay(const Rva003844D7 *stats);

private:
	_STL::map<unsigned char, Int> m_intStats;
	ShortStats m_shortStats[2];
	FloatStats m_floatStats[2];
};
typedef char OpenPlayStatsSize[(sizeof(Rva003844D7) == 0x190) ? 1 : -1];

class Rva0038454E : public Rva00553E47StatsCore
{
public:
	virtual void reset();
	virtual void xferDetails(Xfer *xfer);
	virtual void incorporateStrategic(const Rva0038454E *stats);

private:
	FloatStats m_floatStats[8];
	ShortStats m_shortStats[2];
	FloatStats m_extraFloatStats[5];
};
typedef char StrategicStatsSize[(sizeof(Rva0038454E) == 0x208) ? 1 : -1];

class Rva00385333 : public Rva003844D7
{
public:
	virtual void reset();
	virtual void xferSummary(Xfer *xfer);
	virtual void incorporateTournament(const Rva00385333 *stats);

private:
	unsigned short m_counts[2];
	Int m_values[2];
	_STL::string m_tournamentData;
};
typedef char TournamentStatsSize[(sizeof(Rva00385333) == 0x1A8) ? 1 : -1];

class PSPlayerStats
{
public:
	PSPlayerStats(Int playerID = 0);			// 0x0055621F
	PSPlayerStats(const PSPlayerStats &);	// out of line; the getter copies through it
	~PSPlayerStats();							// out of line (GameSpyInfo's constructor registers it for unwinding, so it releases strings)
	void reset();								// 0x00552CB8 (the map spells it on a placeholder class)
	void setID(Int playerID);
	void incorporate(const PSPlayerStats *stats);
	void incorporate(const Rva00385333 *stats);
	void incorporate(const Rva003844D7 *stats);
	void incorporate(const Rva0038454E *stats);

private:
	typedef Rva00553E47StatsCore StatsBlock;
	Int m_profileID;
	Int m_locale;
	Rva00385333 m_tournamentStats;
	Rva003844D7 m_openPlayStats;
	Rva0038454E m_strategicStats;
};
typedef char PSPlayerStatsSize[(sizeof(PSPlayerStats) == 0x548) ? 1 : -1];

// The statistics record a player's saved online counters are added to: the per-category tables, then the two running totals,
// the five counters and the profile id (the layout of GameSpy's statistics core).
struct OnlineMiscProfileStats
{
	unsigned char m_tables[0x13C];
	UnsignedInt m_totals[2];
	unsigned short m_counts[5];
	Int m_profileID;
};
typedef char OnlineMiscProfileStatsSize[(sizeof(OnlineMiscProfileStats) == 0x154) ? 1 : -1];

#endif
