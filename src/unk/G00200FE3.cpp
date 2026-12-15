// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00200FE3 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00200FE3 size=129 name=?parseAerialPathfindNoFlyZoneDefinition@@YAXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "Common/INI.h"
#include "Common/AsciiString.h"
#include "Common/ThingTemplate.h"
#include "GameLogic/TerrainLogic.h"
#include "GameLogic/Map/PolygonTrigger.h"
#include "Draft/AerialPathfinder.h"

extern AerialPathfinder *TheAerialPathfinder;

void parseAerialPathfindNoFlyZoneDefinition(INI *ini)
{
	AsciiString name(ini->getNextSubToken("TriggerArea"));
	PolygonTrigger *area = TheTerrainLogic->getTriggerAreaByName(name);
	Real height = ini->scanReal(ini->getNextSubToken("Height"));
	if (area)
		TheAerialPathfinder->addNoFlyZone(area, height);
}
