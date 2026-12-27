// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DTerrainTracks.h: terrain tracks rendering system.
#pragma once
#ifndef BFME2_W3DTERRAINTACKS_H
#define BFME2_W3DTERRAINTACKS_H

#include <stddef.h>
#include "Common/GameType.h"
#include "WWLib/RefCountClass.h"
#include "WWMath/Vector2.h"
#include "WWMath/Vector3.h"
#include "WW3D2/ShaderClass.h"
#include "WW3D2/TextureAsset.h"

class DX8VertexBufferClass;
class DX8IndexBufferClass;
class VertexMaterialClass;
class RenderObjClass;
class Drawable;
class SceneClass;

class TerrainTracksRenderObjClass : public RefCountClass
{
public:
	void resetTrack();
	void addCapEdgeToTrack(Real x, Real y);
	struct edgeInfo {
		Vector3 endPointPos[2];
		Vector2 endPointUV[2];
		Int timeAdded;
		Real alpha;
	};

	Vector3 m_endPoints[2];
	unsigned char m_reserved[12];
	TextureAsset m_stageZeroTexture;
	Int m_activeEdgeCount;
	Int m_totalEdgesAdded;
	const Drawable *m_ownerDrawable;
	edgeInfo m_edges[100];
	Vector3 m_lastAnchor;
	Int m_bottomIndex;
	Int m_topIndex;
	Bool m_haveAnchor;
	Bool m_bound;
	Real m_width;
	Real m_length;
	Bool m_airborne;
	Bool m_haveCap;
	TerrainTracksRenderObjClass *m_nextSystem;
	TerrainTracksRenderObjClass *m_prevSystem;
};

extern bool bfmeCameraProjectionOverride;

class TerrainTracksRenderObjClassSystem
{
public:
	TerrainTracksRenderObjClassSystem();
	~TerrainTracksRenderObjClassSystem();

	void ReAcquireResources();
	void ReleaseResources();
	void Reset();
	void unbindTrack(TerrainTracksRenderObjClass *mod);
	void releaseTrack(TerrainTracksRenderObjClass *mod);
	void update();
	void flush();

	DX8VertexBufferClass *m_vertexBuffer;
	DX8IndexBufferClass *m_indexBuffer;
	VertexMaterialClass *m_vertexMaterialClass;
	ShaderClass m_shaderClass;
	TerrainTracksRenderObjClass *m_usedModules;
	TerrainTracksRenderObjClass *m_freeModules;
	SceneClass *m_TerrainTracksScene;
	Int m_edgesToFlush;
	Int m_maxTankTrackOpaqueEdges;
	Int m_maxTankTrackFadeDelay;
};

extern TerrainTracksRenderObjClassSystem *TheTerrainTracksRenderObjClassSystem;

typedef char TerrainTracksSystemSize[(sizeof(TerrainTracksRenderObjClassSystem) == 0x28) ? 1 : -1];
typedef char TerrainTracksSystemUsedOffset[(offsetof(TerrainTracksRenderObjClassSystem, m_usedModules) == 0x10) ? 1 : -1];
typedef char TerrainTracksSystemEdgesOffset[(offsetof(TerrainTracksRenderObjClassSystem, m_edgesToFlush) == 0x1C) ? 1 : -1];
typedef char TerrainTracksSystemFadeOffset[(offsetof(TerrainTracksRenderObjClassSystem, m_maxTankTrackFadeDelay) == 0x24) ? 1 : -1];

#endif
