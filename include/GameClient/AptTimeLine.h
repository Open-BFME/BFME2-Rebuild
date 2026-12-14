// AptTimeLine.h: the end-of-game timeline screen (the statistics graphs of the score screens).
//
// Target facts (retail game.dat, RVAs; only what the rows written so far prove):
//  - Derives from _bfme_AptGameWindow (members from +0x27C). The constructors are 0x005202C8 (one argument), 0x0051FAFC and the
//    copy constructor 0x0051F87B; the destructor is 0x005204EF; the deleting destructor 0x005206E2. SIZE is not established.
//  - +0x288 and +0x28C are the begin and end of a vector of 0x50-byte player records (PlayerColor 0x0051E8C8 and PlayerFaction 0x0051EC4E
//    index it; CollectAllPlayerData 0x0051FA13 walks it). A record keeps the player's name as a UnicodeString at +4, a 24-bit colour
//    at +8 and the faction name as an AsciiString at +0xC; the rest is not recovered.
//  - +0x2B8 and +0x2BC are the begin and end of a vector of floats, the graph focus values GraphFocus 0x0051EA7A stores as hundredths.
#pragma once
#ifndef BFME2_APTTIMELINE_H
#define BFME2_APTTIMELINE_H

#include <vector>
#include "GameClient/BfmeAptGameWindow.h"
#include "GameClient/GameStats.h"
#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include "Common/NameKeyGenerator.h"
#include "WWMath/Vector2.h"

struct AptTimeLineScoreSample
{
	unsigned char m_x00[4];			// +0x00 not recovered
	int m_resources;				// +0x04: graphed as "Resources"
	float m_score;					// +0x08: graphed as "FinalScore"
	short m_units;					// +0x0C: graphed as "Units"
	short m_structures;				// +0x0E: graphed as "Structures"
	unsigned char m_x10[4];			// +0x10 not recovered
};
typedef char AptTimeLineScoreSampleSizeCheck[sizeof(AptTimeLineScoreSample) == 0x14 ? 1 : -1];

struct AptTimeLineTurnSample
{
	AptTimeLineTurnSample &operator=(const AptTimeLineTurnSample &that);	// 0x0051E437: copies the three counts only
	unsigned char m_x00[4];			// +0x00 not recovered
	short m_territories;			// +0x04: graphed as "Territories"
	short m_units;					// +0x06: graphed as "Units"
	short m_structures;				// +0x08: graphed as "Structures"
	unsigned char m_x0A[2];			// +0x0A not recovered
};
typedef char AptTimeLineTurnSampleSizeCheck[sizeof(AptTimeLineTurnSample) == 0xC ? 1 : -1];

struct AptTimeLinePlayer
{
	unsigned char m_x00[4];			// +0x00 not recovered
	UnicodeString m_name;			// +0x04: the player's name (CollectAllPlayerData 0x0051FA13 passes it to the window manager's text setter)
	unsigned int m_color;			// +0x08: the colour in the low 24 bits
	AsciiString m_faction;			// +0x0C: the faction name
	int m_outcome;					// +0x10: the "StrategicEnd" query answers yes while the first record holds 0 or 1
	_STL::vector<AptTimeLineScoreSample> m_scoreSamples;	// +0x14: the samples of a skirmish or campaign graph
	_STL::vector<AptTimeLineTurnSample> m_turnSamples;		// +0x20: the samples of a War of the Ring graph
	unsigned char m_x2C[0x24];		// +0x2C not recovered
};
typedef char AptTimeLinePlayerSizeCheck[sizeof(AptTimeLinePlayer) == 0x50 ? 1 : -1];

// One line of the graph: the samples of one player seen through one statistic
// (0 units, 1 structures, 2 resources, 3 territories, 4 final score).
class AptTimeLineSeries
{
public:
	virtual int count() = 0;
	virtual float value(int index) = 0;

	const AptTimeLinePlayer *m_player;		// +0x04
	int m_statistic;						// +0x08
};

class AptTimeLineScoreSeries : public AptTimeLineSeries
{
public:
	virtual int count();
	virtual float value(int index);
};

class AptTimeLineTurnSeries : public AptTimeLineSeries
{
public:
	virtual int count();
	virtual float value(int index);
};

// The screen rectangle of the graph and the ranges mapped onto it.
struct AptTimeLineGraphArea
{
	void set(const Vector2 &origin, const Vector2 &size, int count, float maxValue);
	Vector2 point(AptTimeLineSeries *series, int index);

	Vector2 m_origin;		// +0x00
	Vector2 m_size;			// +0x08
	int m_count;			// +0x10: the number of samples across the width
	float m_maxValue;		// +0x14: the value at the top of the area
};

struct GameWindowCreationData;

class AptTimeLine : public _bfme_AptGameWindow
{
public:
	AptTimeLine(GameWindowCreationData *);								// 0x005202C8
	void PlayerColor(int index, char *buffer, bool query);			// The Apt extern answering a player's colour as "%#x"
	void PlayerFaction(int index, char *buffer, bool query);		// The Apt extern answering a player's faction name
	void GraphFocus(int index, const char *value, bool query);		// Stores a graph focus value (the text as hundredths)
	void bfmeGo1020M(int);									// 0x0051E3A3: takes the window focus and starts the first step
	void openSaveScreen(const char *);						// 0x0051E3C3: opens the save screen for the finished game
	void OnButtonContinue(const char *);							// The continue button
	static void rva0051ED7E();
	void ScreenQuery(int query, char *buffer, bool isSet);	// The Apt extern behind the "TimeLine:..." screen queries

	int m_state;											// +0x27C (bfmeGo1020M 0x0051E3A3 sets it to 1)
	unsigned char m_gap280[0x284 - 0x280];						// +0x280 not recovered
	int m_screenMode;										// +0x284: answered as "TimeLine:ScreenMode"
	_STL::vector<AptTimeLinePlayer> m_players;					// +0x288 (begin, end and capacity of the player records)
	bool m_localPlayerIsObserver;							// +0x294: answered as "TimeLine:LocalPlayerIsObserver"
	unsigned char m_gap295[0x2B8 - 0x295];							// +0x295 not recovered
	_STL::vector<float> m_graphFocus;							// +0x2B8 (begin, end and capacity of the graph focus values)
	unsigned char m_gap2C4[0x2F4 - 0x2C4];						// +0x2C4 not recovered (SIZE 0x2F4, screen factory 0x002D2147)
};

extern _STL::vector<NameKeyType> TheEarnedHeroAwards;	// The awards counted by "TimeLine:NumCahAwards"

class AptTimeLineStats
{
public:
	void SetPlayerFocus(const char *text);

private:
	GameStatsTable *m_table;
	_STL::vector<int> m_focusedPlayers;
	int m_playerCount;
	bool m_includeLocalPlayer;
};

#endif
