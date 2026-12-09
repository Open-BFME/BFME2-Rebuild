// GameSorter.h: the sort state of a multiplayer lobby's games list (the custom-match and LAN lobby screens embed one, SIZE 0x1C).
//
// Target facts (retail game.dat, RVAs): constructor 0x00580842 (takes the owning screen's Apt callback host, binds the sort
// callbacks OnSortName 0x005801C0, OnSortMap 0x005801CA, OnSortPlayers 0x005801D4, OnSortPing 0x005801DE and OnSortStatus
// 0x005801E8 through it, stores 4 at +0x0C, 8 at +0x10, clears the byte at +0x14, sets the byte at +0x15 and clears +0x18).
// 0x00580172 tests and clears the byte at +0x14 (the sort changed since the list was last filled); 0x00580316 stores the sort
// columns in a GameModePreferences and 0x00580263 reads them back. Only what the screens read is declared; the rest of the
// class (its sort over the game records, 0x005803C0 and the std::sort instantiation) is rows of src/unk/O005801C0.cpp.
#pragma once
#ifndef BFME2_GAMESORTER_H
#define BFME2_GAMESORTER_H

class GameModePreferences;
class LANGameInfo;

class GameSorter
{
public:
	void rva00580263(GameModePreferences *);	// Reads the sort columns back from the preferences
	void rva00580316(GameModePreferences *);	// Stores the sort columns in the preferences
	bool rva00580172();
	void clear();
	void addGame(LANGameInfo *game);
	LANGameInfo *getGame(unsigned int index);							// Whether the sort changed since the last list refresh (reads and clears the byte at +0x14)

	void rva00580182(int column);				// Selects a sort column (selecting the current one again flips its direction)
	void OnSortName(const char *);
	void OnSortMap(const char *);
	void OnSortPlayers(const char *);
	void OnSortPing(const char *);
	void OnSortStatus(const char *);

	unsigned char m_x00[0xC];					// +0x00
	int m_column;								// +0x0C
	int m_previousColumn;						// +0x10
	bool m_changed;								// +0x14
	bool m_x15;									// +0x15
	unsigned char m_x16[0x2];					// +0x16
	int m_statusSortCount;						// +0x18
};
typedef char GameSorterSize[sizeof(GameSorter) == 0x1C ? 1 : -1];

#endif
