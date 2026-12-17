#pragma once

#include "Common/Coord3D.h"

struct ArmySpawnPoint
{
	ArmySpawnPoint(Int regionID);
	ArmySpawnPoint(const ArmySpawnPoint &other);

	Int m_regionID;
	Coord3D m_spawnPoint;
	Coord3D m_gatherPoint;
	Bool m_valid;
};

class ArmyPlacer
{
public:
	Bool GetDefenderReinforcementWaypointLocations(Coord3D *spawnPoint, Coord3D *gatherPoint);	// 0x0037F59B
	Bool GetStartPosWaypointLocations(Int playerIndex, Coord3D *startPos, Coord3D *rallyPos);	// 0x0037F62D
};
