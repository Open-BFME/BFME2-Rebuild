// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DTerrainVisual.h: the W3D terrain visual (TheTerrainVisual), promoted from its Draft.
// Target facts: the virtual order is the table the constructor stores at offset 0; each slot is
// confirmed by its retail target. Slots whose real name is unknown are named after their retail target,
// and their parameters stay undeclared until a caller or body shows them. The base classes and the
// object size are not established yet; the methods read the terrain render object at offset 20 and the
// logic height map at offset 28.
#pragma once
#ifndef BFME2_W3DTERRAINVISUAL_H
#define BFME2_W3DTERRAINVISUAL_H

#include "Common/GameType.h"

class AsciiString;
class BaseHeightMapRenderObjClass;
template <class AREA> class AreaSet;
class ChunkInputStream;
class Coord3D;
class Drawable;
class GeometryInfo;
struct ICoord2D;
class Matrix3D;
class Object;
struct RGBColor;
class RiverArea;
class StandingWaveArea;
class TBuff;
class TerrainType;
class ThingTemplate;
class Vector3;
class W3DBuffDrawModuleData;
class W3DTreeDrawModuleData;
class WaterWaveArea;
class WorldHeightMap;
class Xfer;

class W3DTerrainVisual
{
public:
	virtual ~W3DTerrainVisual();	// slot 0
	virtual void loadPostProcess();	// slot 1: the snapshot table's empty post-load hook
	virtual const char *GetSnapshotName() const;	// slot 2: returns "W3DTerrainVisual"
	virtual void xfer(Xfer *);	// slot 3
	virtual bool load(const AsciiString &, ChunkInputStream *, AreaSet<StandingWaveArea> *, AreaSet<RiverArea> *, AreaSet<WaterWaveArea> *);	// slot 4
	virtual void rva00091D32();	// slot 5: forwards to the render object's slot 132
	virtual void getTerrainColorAt(float, float, RGBColor *);	// slot 6
	virtual TerrainType *getTerrainTile(float, float);	// slot 7
	virtual bool intersectTerrain(Coord3D *, Coord3D *, Coord3D *);	// slot 8
	virtual void setTerrainTracksDetail();	// slot 9: resets the terrain-track system's detail, as in Zero Hour
	virtual void addFactionBib(Object *, bool, float);	// slot 10
	virtual void removeFactionBib(Object *);	// slot 11: removes the bib by the object's id
	virtual void addFactionBibDrawable(Drawable *, bool, float);	// slot 12
	virtual void removeFactionBibDrawable(Drawable *);	// slot 13: removes the bib by the drawable's id
	virtual void removeAllBibs();	// slot 14
	virtual void removeBibHighlighting();	// slot 15: forwards to the render object's bib-highlight reset
	virtual void rva00091E19(const Coord3D *, float, int);	// slot 16
	virtual void rva00091E38();	// slot 17: per-frame tree and shrub buffer update through the render object
	virtual void removeTreesAndPropsForConstruction(const Coord3D *, const GeometryInfo &, float);	// slot 18
	virtual void rva00091E64(const Coord3D *, const GeometryInfo *, float);	// slot 19
	virtual void addProp(const ThingTemplate *, const Coord3D *, float, float);	// slot 20
	virtual void addTree(DrawableID id, Coord3D location, Real scale, const Matrix3D *transform,
		Real randomScaleAmount, const W3DTreeDrawModuleData *data, Int shadowType,
		const AsciiString &shadowTextureName, const AsciiString &templateName);	// slot 21
	virtual void rva00091EDD(Int id);	// slot 22: forwards a tree id to the render object (it returns with ret 4)
	virtual void rva00091EEC(Vector3, float);	// slot 23
	virtual TBuff *addBuff(Drawable *drawable, const W3DBuffDrawModuleData *data);	// slot 24
	virtual void removeBuff(TBuff *buff);	// slot 25
	virtual void addShrub(DrawableID id, Coord3D location, Real scale, const Matrix3D *transform,
		Real randomScaleAmount, const W3DTreeDrawModuleData *data, Int shadowType,
		const AsciiString &shadowTextureName, const AsciiString &templateName);	// slot 26
	virtual void pushAsideShrubs(Object *object);	// slot 27
	virtual Bool pushAsideTree(DrawableID id, const Coord3D *direction);	// slot 28
	virtual Bool rva00091F62(UnsignedInt, Int);	// slot 29
	virtual Bool rva00091F73(UnsignedInt, Bool);	// slot 30
	virtual Bool isTreeFaded(DrawableID id);	// slot 31
	virtual Bool isTreeToppled(DrawableID id);	// slot 32
	virtual void rva00091DB2();	// slot 33
	virtual void setRawMapHeight(const ICoord2D *, int);	// slot 34: writes a border-adjusted logic height, then notifies the render object
	virtual void rva000926AC(const AsciiString &, bool, const AsciiString &);	// slot 35

protected:
	UnsignedByte m_unk0x04[0x10];
	BaseHeightMapRenderObjClass *m_terrainRenderObject;	// offset 20
	UnsignedByte m_unk0x18[4];
	WorldHeightMap *m_logicHeightMap;	// offset 28
};

// The terrain visual singleton (TerrainLogic::update calls slot 17 once a frame, after the water list).
extern W3DTerrainVisual *TheTerrainVisual;

#endif
