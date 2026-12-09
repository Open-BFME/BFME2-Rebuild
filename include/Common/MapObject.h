// MapObject.h: one object placed in a map file (Zero Hour Common/MapObject.h).
// Retail allocates it with the plain allocator in duplicate and frees it the
// same way in the deleting destructor, so there is no memory-pool glue. The
// virtual table holds only that deleting destructor.
// Retail moves the list link to the first field after the table pointer
// (Zero Hour keeps it after m_angle): fastAssignAllUniqueIDs walks the list
// through it. Each field names the access that places it.
#pragma once
#ifndef BFME2_MAPOBJECT_H
#define BFME2_MAPOBJECT_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/Coord3D.h"
#include "Common/Dict.h"

class RenderObjClass;
class ThingTemplate;
class Shadow;
enum BridgeTowerType;
class DataChunkOutput;
class MapObjectWriterFilter;

class MapObject
{
	friend void bfmeWriteObjectsDataChunk(MapObject *objects, DataChunkOutput *output, MapObjectWriterFilter *filter);

public:
	enum { MO_SELECTED = 0x1, MO_LIGHT = 0x2, MO_WAYPOINT = 0x4, MO_SCORCH = 0x8 };

	static MapObject **TheMapObjectListPtr;

	enum Flag
	{
		FLAG_BRIDGE_POINT1 = 0x00000010,
		FLAG_BRIDGE_POINT2 = 0x00000020
	};

	virtual ~MapObject();

	const Coord3D *getLocation();
	const AsciiString &getName() const { return m_objectName; }

	Bool getFlag(Int flag) const { return (m_flags & flag) ? true : false; }
	Bool isWaypoint() const { return (m_runtimeFlags & MO_WAYPOINT) != 0; }

	const ThingTemplate *getThingTemplate(void) const;
	void setLocation(const Coord3D *location);	// stores the position, then runs bfmeAfterEOC
	void bfmeAfterEOC(void);
	void setRenderObj(RenderObjClass *pObj);
	RenderObjClass *getBridgeRenderObject(BridgeTowerType type);
	void setBridgeRenderObject(BridgeTowerType type, RenderObjClass *renderObj);

	// validate calls verifyValidTeam, then verifyValidUniqueID.
	void validate(void);
	void verifyValidTeam(void);
	void verifyValidUniqueID(void);
	static void fastAssignAllUniqueIDs(void);
	static Int countMapObjectsWithOwner(const AsciiString &n);

	// Retail reads the list head through a pointer to the head.
	static MapObject *getFirstMapObject(void) { return *TheMapObjectListPtr; }
	MapObject *getNext(void) { return m_nextMapObject; }
	Dict *getProperties(void) { return &m_properties; }

private:
	MapObject *m_nextMapObject;				// fastAssignAllUniqueIDs follows it
	Coord3D m_location;						// duplicate copies it as the constructor's first argument
	AsciiString m_objectName;				// duplicate passes its address as the name
	const ThingTemplate *m_thingTemplate;	// duplicate passes it as the last constructor argument
	Real m_angle;							// duplicate loads it as the angle
	Int m_flags;							// getFlag
	Dict m_properties;						// verifyValidTeam and duplicate take its address
	Int m_color;							// duplicate copies it after construction
	RenderObjClass *m_renderObj;			// setRenderObj
	Shadow *m_shadowObj;					// Zero Hour's order; no retail access checked yet
	RenderObjClass *m_bridgeTowers[4];		// BRIDGE_MAX_TOWERS; set/getBridgeRenderObject
	Int m_runtimeFlags;						// duplicate copies it after construction
	UnsignedByte m_unknownTail[20];			// unresolved; completes the size duplicate allocates
};

// Decides which map objects the chunk writer saves (slot 1; slot 0 is not evidenced).
class MapObjectWriterFilter
{
public:
	virtual void slot0() = 0;
	virtual Bool shouldWrite(MapObject *object) = 0;
};

#endif
