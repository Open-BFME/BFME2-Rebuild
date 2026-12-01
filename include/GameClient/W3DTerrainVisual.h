// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DTerrainVisual.h: the W3D implementation of the client's terrain visual.
// Target facts: the destructor stores two vtables, the Snapshot one at +0 and the SubsystemInterface one at +4;
// the methods read the terrain render object at +0x14, the water render object at +0x18 and the logic height map
// at +0x1C. Virtual slots 6, 7, 8, 14 and 20 of the first table are the named methods below; the other slots
// are not recovered and only hold their positions.
#pragma once
#ifndef BFME2_W3DTERRAINVISUAL_H
#define BFME2_W3DTERRAINVISUAL_H

#include <stddef.h>
#include "Common/AsciiString.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"

class BaseHeightMapRenderObjClass;
class Coord3D;
class TerrainType;
class ThingTemplate;
class WaterRenderObjClass;
class WorldHeightMap;
struct RGBColor;

class TerrainVisual : public Snapshot, public SubsystemInterface
{
protected:
	AsciiString m_filenameString;		// +0x10
};

class W3DTerrainVisual : public TerrainVisual
{
public:
	virtual void vslot4();
	virtual void vslot5();
	virtual void getTerrainColorAt(Real x, Real y, RGBColor *pColor);
	virtual TerrainType *getTerrainTile(Real x, Real y);
	virtual Bool intersectTerrain(Coord3D *rayStart, Coord3D *rayEnd, Coord3D *result);
	virtual void vslot9();
	virtual void vslot10();
	virtual void vslot11();
	virtual void vslot12();
	virtual void vslot13();
	virtual void removeAllBibs();
	virtual void vslot15();
	virtual void vslot16();
	virtual void vslot17();
	virtual void vslot18();
	virtual void vslot19();
	virtual void addProp(const ThingTemplate *tTemplate, const Coord3D *pos, Real angle, Real scale);

protected:
	BaseHeightMapRenderObjClass *m_terrainRenderObject;	// +0x14
	WaterRenderObjClass *m_waterRenderObject;		// +0x18
	WorldHeightMap *m_logicHeightMap;			// +0x1C
	Bool m_isWaterGridRenderingEnabled;			// +0x20
};

#endif
