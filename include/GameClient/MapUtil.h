// MapUtil.h: the map-list and start-position helpers (GameClient/MapUtil). Only the functions a
// written body calls are declared; signatures are the map's decorated names.
#pragma once
#ifndef BFME2_MAPUTIL_H
#define BFME2_MAPUTIL_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"

class GameInfo;
class GameWindow;
class MapMetaData;
class Coord3D;

void positionStartSpots(AsciiString mapName, GameWindow **buttonMapStartPositions, GameWindow *mapWindow, GameWindow *extra);
void positionStartSpots(GameInfo *myGame, GameWindow **buttonMapStartPositions, GameWindow *mapWindow, GameWindow *extra);

void positionAdditionalImages(MapMetaData *map, GameWindow *mapWindow, Bool force);
void positionStartSpotControls(GameWindow *startSpot, GameWindow *mapWindow, Coord3D *position, MapMetaData *map, GameWindow *buttonMapStartPositions[]);

// The map list's sort predicates over map entries (the map spells both Rva...Cmp; role-inferred behaviour).
struct Rva0030145CCmp														// by player count, then display name
{
	bool operator()(MapMetaData *a, MapMetaData *b) const;					// 0x0030145C
};

struct Rva003014D6Cmp														// by file name without its directory
{
	bool operator()(MapMetaData *a, MapMetaData *b) const;					// 0x003014D6
};

Bool Rva00300E42Check(GameInfo *game);										// map-transfer eligibility check

#endif
