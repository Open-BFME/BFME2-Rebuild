// BaseHeightMapRenderObjClass.h: the terrain render object that W3DTerrainLogic forwards its height, cliff and
// line-of-sight queries to (TheTerrainRenderObject, VA 0x00DE1EAC). Only the members W3DTerrainLogic calls are
// declared; the layout is not recovered (a generated vtable draft lives in Draft/BaseHeightMapRenderObjClass.h and
// is not included anywhere). Target facts: each W3DTerrainLogic wrapper loads the pointer and calls or tail-jumps to
// the member named in its comment.
#pragma once
#ifndef BFME2_BASEHEIGHTMAPRENDEROBJCLASS_H
#define BFME2_BASEHEIGHTMAPRENDEROBJCLASS_H

#include <stddef.h>
#include <vector>
#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/Coord3D.h"
#include "Common/IRegion2D.h"
#include "Common/Snapshot.h"
#include "WW3D2/RenderObjClass.h"
#include "WW3D2/DX8CleanupHook.h"
#include "WW3D2/TextureAsset.h"
#include "GameClient/W3DSnowManager.h"
#include "WWMath/Vector3.h"

class W3DTerrainLogic;
class GeometryInfo;
class DataChunkOutput;
class WorldHeightMap;
class W3DShroud;
class W3DTaint;
class W3DBibBuffer;
class W3DPropBuffer;
class W3DTreeBuffer;
class W3DRoadBuffer;
class W3DBridgeBuffer;
class FrustumClass;
class RefRenderObjListIterator;
class VertexBufferClass;
class IndexBufferClass;
class VertexMaterialClass;
class Drawable;
class Object;
class TBuff;
class W3DBuffDrawModuleData;
class W3DTreeDrawModuleData;
class W3DBuffBuffer;
class Matrix3D;
class Vector3;
enum Scorches;

#define MAX_SCORCH_MARKS 500

// One scorch mark. Retail's xfer saves each ring slot through Xfer::operator==(Snapshot &),
// so the slot starts with a Snapshot vptr.
class TScorch : public Snapshot
{
public:
	Vector3 location;
	Real radius;
	Int scorchType;
	Bool rendered;

protected:
	virtual void loadPostProcess() {}
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);
};

class BaseHeightMapRenderObjClass : public RenderObjClass, public DX8_CleanupHook, public Snapshot
{
public:
	BaseHeightMapRenderObjClass();
	virtual ~BaseHeightMapRenderObjClass();

	virtual void Notify_Added(SceneClass *scene);
	virtual bool Cast_Ray(RayCollisionTestClass &raytest);
	virtual void Get_Obj_Space_Bounding_Sphere(SphereClass &sphere) const;
	virtual void Get_Obj_Space_Bounding_Box(AABoxClass &box) const;
	virtual void On_Frame_Update();

	virtual void ReleaseResources(void);
	virtual void ReAcquireResources(void);

	virtual void vslot129();
	virtual void vslot130();
	virtual Int initHeightData(Int x, Int y, WorldHeightMap *pMap, RefRenderObjListIterator *pLightsIterator);
	virtual void vslot132() = 0;
	virtual Int vslot133();
	virtual void vslot134(const void *bounds, Int mode);
	virtual void adjustTerrainLOD(Int adj);
	virtual void doPartialUpdate(const IRegion2D &partialRange, WorldHeightMap *htMap, RefRenderObjListIterator *pLightsIterator) = 0;
	virtual void vslot137(Int value);
	virtual void reset();
	virtual void vslot139(Bool flag);
	virtual void vslot140(IRegion2D *region) = 0;
	virtual void vslot141(const void *view, AABoxClass *box) = 0;
	virtual Bool vslot142(Int value);
	virtual void vslot143();
	virtual Int vslot144();
	virtual Real getHeightMapHeight(Real x, Real y, Coord3D *normal) const;
	virtual Real getMaxCellHeight(Real x, Real y) const;
	virtual Int vslot147() = 0;

	Real getMaxHeight() const;
	Bool isInitialized() const;
	void updateScorches(void);	// 0x000678BB
	void freeScorchBuffers(void);
	void clearAllScorches(void);
	void addScorch(Vector3 location, Real radius, Scorches type);	// 0x00067EA3
	void removeScorchesInRadius(Vector3 location, Real radius);
	void drawScorches(void);	// 0x000693AE
	void clearTreeShadows(void);
	void setTerrainDefaultStates(void);
	void allocateTreeShadowBuffers(void);
	void freeTreeShadowBuffers(void);
	Bool isClearLineOfSight(const Coord3D &start, const Coord3D &end) const;
	Real EstimateMaxHeightAlongLine(const Coord3D &start, const Coord3D &end) const;
	void CheckCorners(Int x, Int y, Int heightMax, Int heightMin, Int slopeMax, Int slopeMin, Bool *heightIn, Bool *slopeIn);
	void writeEnvironmentData(DataChunkOutput *chunk);
	Int getStaticDiffuse(Int x, Int y, Bool flag = true);
	Bool showAsVisibleCliff(Int x, Int y) const;
	Bool showAsVisibleImpassable(Int x, Int y) const;
	Bool isCliffCell(Real x, Real y);
	UnsignedByte rva0006B187(Real x, Real y);
	UnsignedByte rva00067225(Real x, Real y);
	Bool rva00067298(Real x, Real y);
	UnsignedByte rva0006730B(Real x, Real y);
	void rva0006ABE7(AsciiString textureName, Bool flag);
	void rva0006ACBD(AsciiString textureName);
	Bool evaluateAsVisibleCliff(Int x, Int y, Real tanImpassableRad);
	Bool evaluateAsVisibleImpassable(Int x, Int y, Real maxSlope);
	void updateViewImpassableAreas(Bool partial, Int minX, Int maxX, Int minY, Int maxY);
	void setTimeOfDay(Int tod);
	void loadRoadsAndBridges(W3DTerrainLogic *terrain, Bool saveGame);
	Bool getMaximumVisibleBox(const FrustumClass &frustum, AABoxClass *box, Bool ignoreMaxHeight);
	void addTerrainBib(Vector3 corners[4], ObjectID id, Bool highlight);
	void addTerrainBibDrawable(Vector3 corners[4], DrawableID id, Bool highlight);
	void removeTerrainBib(ObjectID id);
	void removeTerrainBibDrawable(DrawableID id);
	void removeAllTerrainBibs();
	void removeTerrainBibHighlighting();
	void morphShrubsAndRemovePropsInRadius(const Coord3D *pos, Real radius, Int morphType);
	void updateTreesAndShrubs();
	TBuff *addBuff(Drawable *drawable, const W3DBuffDrawModuleData *data);
	void removeBuff(TBuff *buff);
	void pushAsideShrubs(Object *object);
	void addShrub(DrawableID id, Coord3D location, Real scale, const Matrix3D *transform,
		Real randomScaleAmount, const W3DTreeDrawModuleData *data, Int shadowType,
		const AsciiString &shadowTextureName, const AsciiString &templateName);
	Bool updateTreePosition(DrawableID id, Coord3D location, const Matrix3D *transform);
	void removePropsForConstruction(const Coord3D *pos, const GeometryInfo &geom, Real angle);
	void addTree(DrawableID id, Coord3D location, Real scale, const Matrix3D *transform,
		Real randomScaleAmount, const W3DTreeDrawModuleData *data, Int shadowType,
		const AsciiString &shadowTextureName, const AsciiString &templateName);
	Bool pushAsideTree(DrawableID id, const Coord3D *direction);
	Bool morphTree(DrawableID id, Int morphMode);
	Bool fadeTree(DrawableID id, Bool fade);
	Bool isTreeFaded(DrawableID id);
	void removeTree(Int id);	// Zero Hour's removeTree, which takes a DrawableID; W3DTerrainVisual passes its Int id
	void removeTreesAndPropsForConstruction(const Coord3D *pos, const GeometryInfo &geom, Real angle);
	void clearAllBuffs();
	void clearAllProps();
	void addProp(Int id, Coord3D location, Real angle, Real scale, const AsciiString &modelName, Bool flag);
	void removeProp(Int id);
	Bool rva000683AC(Int id, Coord3D location, Real angle, Real scale);	// moves a prop already in the prop buffer

	WorldHeightMap *getMap() const { return m_map; }
	Real getTransparentWaterDepth() const { return m_transparentWaterDepth; }
	Real getMinWaterOpacity() const { return m_minWaterOpacity; }
	void setTransparentWaterDepth(Real depth) { m_transparentWaterDepth = depth; }
	void setMinWaterOpacity(Real opacity) { m_minWaterOpacity = opacity; }

protected:
	virtual void loadPostProcess() {}
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

public:
	VertexBufferClass *m_vertexScorch;
	IndexBufferClass *m_indexScorch;
	TextureAsset m_scorchTexture;
	Int m_curNumScorchVertices;
	Int m_curNumScorchIndices;
	TScorch m_scorches[MAX_SCORCH_MARKS];
	Int m_numScorches;
	Int m_scorchesInBuffer;
	Int m_scorchRingHead;
	Real m_curImpassableSlope;
	UnsignedByte m_unk0x37A0[4];
	VertexBufferClass *m_vertexTreeShadow;
	IndexBufferClass *m_indexTreeShadow;
	Int m_treeShadowsInBuffer;
	Int m_curNumTreeShadowVertices;
	Int m_curNumTreeShadowIndices;
	Int m_maxTreeShadowVertices;
	Int m_maxTreeShadowIndices;
	WorldHeightMap *m_map;
	UnsignedByte m_unk0x37C4[0x10];
	Bool m_unk0x37D4;
	UnsignedByte m_unk0x37D5[3];
	Real m_minHeight;			// lowest height sample (Get_Obj_Space_Bounding_Box)
	Real m_maxHeight;			// highest height sample (Get_Obj_Space_Bounding_Box)
	Bool m_unk0x37E0;		// FlatHeightMapRenderObjClass::doPartialUpdate passes it to each tile it updates
	UnsignedByte m_unk0x37E1[3];
	Real m_transparentWaterDepth;
	Real m_minWaterOpacity;
	std::vector<bool> m_showAsVisibleCliff;
	std::vector<bool> m_showAsVisibleImpassable;
	UnsignedByte m_unk0x3814[4];
	VertexMaterialClass *m_vertexMaterialClass;
	BfmeResetTextureRef m_stageThreeTexture;
	AsciiString m_unk0x3820;	// the second string writeEnvironmentData saves
	UnsignedByte m_unk0x3824[4];
	BfmeResetTextureRef m_stageTwoTexture;
	AsciiString m_unk0x382C;	// the first string writeEnvironmentData saves
	UnsignedByte m_unk0x3830[4];
	Bool m_unk0x3834;		// the byte writeEnvironmentData saves after the water values
	UnsignedByte m_unk0x3835[3];
	BfmeResetTextureRef m_detailTexture1;
	UnsignedByte m_detailTexture1Names[8];
	BfmeResetTextureRef m_detailTexture2;
	UnsignedByte m_detailTexture2Names[8];
	W3DTreeBuffer *m_treeBuffer;
	Snapshot *m_unk0x3854;
	W3DPropBuffer *m_propBuffer;
	W3DBibBuffer *m_bibBuffer;
	Snapshot *m_unk0x3860;
	UnsignedByte m_unk0x3864[8];
	W3DRoadBuffer *m_roadBuffer;
	W3DBridgeBuffer *m_bridgeBuffer;
	W3DBuffBuffer *m_unk0x3874;
	W3DShroud *m_shroud;
	W3DTaint *m_taint;
	Bool m_needFullUpdate;
};

typedef char BaseHeightMapSize[(sizeof(BaseHeightMapRenderObjClass) == 0x3884) ? 1 : -1];
typedef char TScorchSize[(sizeof(TScorch) == 0x1C) ? 1 : -1];
typedef char BaseHeightMapScorchCountOffset[(offsetof(BaseHeightMapRenderObjClass, m_scorchesInBuffer) == 0x3794) ? 1 : -1];
typedef char BaseHeightMapScorchTextureOffset[(offsetof(BaseHeightMapRenderObjClass, m_scorchTexture) == 0xD4) ? 1 : -1];
typedef char BaseHeightMapScorchVertexCountOffset[(offsetof(BaseHeightMapRenderObjClass, m_curNumScorchVertices) == 0xD8) ? 1 : -1];
typedef char BaseHeightMapScorchIndexCountOffset[(offsetof(BaseHeightMapRenderObjClass, m_curNumScorchIndices) == 0xDC) ? 1 : -1];
typedef char BaseHeightMapUnk0x37D4Offset[(offsetof(BaseHeightMapRenderObjClass, m_unk0x37D4) == 0x37D4) ? 1 : -1];
typedef char BaseHeightMapRoadBufferOffset[(offsetof(BaseHeightMapRenderObjClass, m_roadBuffer) == 0x386C) ? 1 : -1];
typedef char BaseHeightMapMapOffset[(offsetof(BaseHeightMapRenderObjClass, m_map) == 0x37C0) ? 1 : -1];
typedef char BaseHeightMapMinHeightOffset[(offsetof(BaseHeightMapRenderObjClass, m_minHeight) == 0x37D8) ? 1 : -1];
typedef char BaseHeightMapMaxHeightOffset[(offsetof(BaseHeightMapRenderObjClass, m_maxHeight) == 0x37DC) ? 1 : -1];
typedef char BaseHeightMapWaterDepthOffset[(offsetof(BaseHeightMapRenderObjClass, m_transparentWaterDepth) == 0x37E4) ? 1 : -1];
typedef char BaseHeightMapWaterOpacityOffset[(offsetof(BaseHeightMapRenderObjClass, m_minWaterOpacity) == 0x37E8) ? 1 : -1];
typedef char BaseHeightMapVisibleCliffOffset[(offsetof(BaseHeightMapRenderObjClass, m_showAsVisibleCliff) == 0x37EC) ? 1 : -1];
typedef char BaseHeightMapVisibleImpassableOffset[(offsetof(BaseHeightMapRenderObjClass, m_showAsVisibleImpassable) == 0x3800) ? 1 : -1];
typedef char BaseHeightMapEnvironmentStringOffset[(offsetof(BaseHeightMapRenderObjClass, m_unk0x3820) == 0x3820) ? 1 : -1];
typedef char BaseHeightMapBibBufferOffset[(offsetof(BaseHeightMapRenderObjClass, m_bibBuffer) == 0x385C) ? 1 : -1];
typedef char BaseHeightMapBuffBufferOffset[(offsetof(BaseHeightMapRenderObjClass, m_unk0x3874) == 0x3874) ? 1 : -1];
typedef char BaseHeightMapShroudOffset[(offsetof(BaseHeightMapRenderObjClass, m_shroud) == 0x3878) ? 1 : -1];
typedef char BaseHeightMapNeedFullUpdateOffset[(offsetof(BaseHeightMapRenderObjClass, m_needFullUpdate) == 0x3880) ? 1 : -1];

extern BaseHeightMapRenderObjClass *TheTerrainRenderObject;

#endif
