// MapMetaDataReader: the INI parse record for one MapCache.ini entry (typed table VA 0x00C68AE8, which the ledger spells "MapCache"; it is NOT MapCache,
// whose size is 0x24): 0xA8 bytes of parsed fields that MapCache::addMap copies into a MapMetaData, then the supply and tech position lists and the
// eight PlayerPosition records. Offsets are compile-checked below; types are what each entry's parse function stores and names are the INI tokens.
// SIZE not established: members reach 0x150, the end of m_players.
#pragma once
#ifndef BFME2_MAP_META_DATA_READER_H
#define BFME2_MAP_META_DATA_READER_H

#include <stddef.h>
#include "Common/GameType.h"
#include "Common/Coord3D.h"
#include "Common/Region3D.h"
#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include <list>
#include "GameClient/MapMetaData.h"


class MapMetaDataReader
{
public:

	Region3D m_extent;                                     // +0x0 extentMin, +0xC extentMax (copied whole into MapMetaData::m_extent)
	Int m_numPlayers;                                      // +0x18 numPlayers
	Bool m_isMultiplayer;                                  // +0x1C isMultiplayer
	Bool m_isScenarioMP;                                   // +0x1D isScenarioMP
	AsciiString m_displayName;                             // +0x20 displayName
	AsciiString m_description;                             // +0x24 description
	Bool m_isOfficial;                                     // +0x28 isOfficial
	Int m_timestampLo;                                     // +0x2C timestampLo
	Int m_timestampHi;                                     // +0x30 timestampHi
	UnsignedInt m_fileSize;                                // +0x34 fileSize
	UnsignedInt m_fileCRC;                                 // +0x38 fileCRC
	Coord3D m_waypoints[8];                                // +0x3C Player_1_Start .. Player_8_Start
	Coord3D m_initialCameraPosition;                       // +0x9C InitialCameraPosition
	// The two coordinate lists the supply and tech parsers push onto (0x00534BAF +0xA8, 0x00534BDC +0xAC; push_front of each parsed Coord3D).
	std::list<Coord3D> m_supplyPositions;                  // +0xA8 supplyPosition
	std::list<Coord3D> m_techPositions;                    // +0xAC techPosition
	// Eight 0x14-byte PlayerPosition records from +0xB0: parsePlayerPosition 0x00535087 reads record (index - 1).
	MapPlayers m_players;                                  // +0xB0 playerPosition (assigned whole to MapMetaData::m_players)
};
typedef char MapMetaDataReader_off_m_extent[(offsetof(MapMetaDataReader, m_extent) == 0x0) ? 1 : -1];
typedef char MapMetaDataReader_off_m_numPlayers[(offsetof(MapMetaDataReader, m_numPlayers) == 0x18) ? 1 : -1];
typedef char MapMetaDataReader_off_m_isMultiplayer[(offsetof(MapMetaDataReader, m_isMultiplayer) == 0x1C) ? 1 : -1];
typedef char MapMetaDataReader_off_m_isScenarioMP[(offsetof(MapMetaDataReader, m_isScenarioMP) == 0x1D) ? 1 : -1];
typedef char MapMetaDataReader_off_m_displayName[(offsetof(MapMetaDataReader, m_displayName) == 0x20) ? 1 : -1];
typedef char MapMetaDataReader_off_m_description[(offsetof(MapMetaDataReader, m_description) == 0x24) ? 1 : -1];
typedef char MapMetaDataReader_off_m_isOfficial[(offsetof(MapMetaDataReader, m_isOfficial) == 0x28) ? 1 : -1];
typedef char MapMetaDataReader_off_m_timestampLo[(offsetof(MapMetaDataReader, m_timestampLo) == 0x2C) ? 1 : -1];
typedef char MapMetaDataReader_off_m_timestampHi[(offsetof(MapMetaDataReader, m_timestampHi) == 0x30) ? 1 : -1];
typedef char MapMetaDataReader_off_m_fileSize[(offsetof(MapMetaDataReader, m_fileSize) == 0x34) ? 1 : -1];
typedef char MapMetaDataReader_off_m_fileCRC[(offsetof(MapMetaDataReader, m_fileCRC) == 0x38) ? 1 : -1];
typedef char MapMetaDataReader_off_m_waypoints[(offsetof(MapMetaDataReader, m_waypoints) == 0x3C) ? 1 : -1];
typedef char MapMetaDataReader_off_m_initialCameraPosition[(offsetof(MapMetaDataReader, m_initialCameraPosition) == 0x9C) ? 1 : -1];
typedef char MapMetaDataReader_off_m_supplyPositions[(offsetof(MapMetaDataReader, m_supplyPositions) == 0xA8) ? 1 : -1];
typedef char MapMetaDataReader_off_m_techPositions[(offsetof(MapMetaDataReader, m_techPositions) == 0xAC) ? 1 : -1];

typedef char MapMetaDataReader_off_m_players[(offsetof(MapMetaDataReader, m_players) == 0xB0) ? 1 : -1];

#endif
