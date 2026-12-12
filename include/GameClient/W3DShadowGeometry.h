// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DShadowGeometry.h: cached mesh geometry used to build volumetric shadows.
// W3DShadowGeometry derives from RefCountClass (+0x0) and HashableClass (+0x8);
// its name is an AsciiString at +0x10, followed by the 160-entry mesh list.
#pragma once
#ifndef BFME2_W3DSHADOWGEOMETRY_H
#define BFME2_W3DSHADOWGEOMETRY_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "WWLib/RefCountClass.h"
#include "WWLib/HashableClass.h"
#include "WWMath/Vector3i.h"
#include "WW3D2/ShareBufferClass.h"

class MeshClass;
class Vector3;
class RenderObjClass;
class HashTableClass;
class W3DShadowGeometry;
class W3DVolumetricShadow;
struct W3DVolumetricShadowRenderTask;

enum
{
	NO_NEIGHBOR = -1,
	MAX_POLYGON_NEIGHBORS = 3,
	MAX_SHADOW_CASTER_MESHES = 160
};

enum
{
	POLY_VISIBLE = 0x01,
	POLY_PROCESSED = 0x02
};

struct NeighborEdge
{
	Short neighborIndex;
	Short neighborEdgeIndex[2];
};

struct PolyNeighbor
{
	Short myIndex;
	Byte status;
	NeighborEdge neighbor[MAX_POLYGON_NEIGHBORS];
};

typedef char PolyNeighborSizeCheck[(sizeof(PolyNeighbor) == 0x16) ? 1 : -1];

class W3DShadowGeometryMesh
{
	friend class W3DShadowGeometry;
	friend class W3DVolumetricShadow;

public:
	W3DShadowGeometryMesh(void);
	~W3DShadowGeometryMesh(void);

	void buildPolygonNormals(void);
	void buildPolygonNeighbors(void);

protected:
	Vector3 *buildPolygonNormal(long polyIndex, Vector3 *normal) const;
	Bool allocateNeighbors(Int numPolys);
	void deleteNeighbors(void);
	void GetPolygonIndex(long polyIndex, Short *indexList) const;
	PolyNeighbor *GetPolyNeighbor(Int polyIndex);

	ShareBufferClass<TriIndex> *m_mesh;
	ShareBufferClass<Vector3> *m_vertexBuffer;
	const Vector3 *m_verts;
	Int m_meshIndex;
	Vector3 *m_polygonNormals;
	Int m_numVerts;
	Int m_numParentVerts;
	Int m_numPolygons;
	UnsignedShort *m_parentVerts;
	PolyNeighbor *m_polyNeighbors;
	Int m_numPolyNeighbors;
	W3DShadowGeometry *m_parentGeometry;
	Bool m_useSharedNormals;
};

typedef char W3DShadowGeometryMeshSizeCheck[(sizeof(W3DShadowGeometryMesh) == 0x34) ? 1 : -1];

class W3DShadowGeometry : public RefCountClass, public HashableClass
{
	friend class W3DVolumetricShadow;
public:
	W3DShadowGeometry(void);
	~W3DShadowGeometry(void);

	virtual const char *Get_Key(void);

	Int initFromHLOD(RenderObjClass *robj);
	Int initFromMesh(RenderObjClass *robj, Int meshIndex, W3DShadowGeometry *geometry);

	const char *Get_Name(void) const { return m_name.str(); }
	void Set_Name(const char *name) { m_name.set(name); }

private:
	AsciiString m_name;
	W3DShadowGeometryMesh m_meshList[MAX_SHADOW_CASTER_MESHES];
	Int m_meshCount;
	Int m_numTotalsVerts;
};

class W3DShadowGeometryManager
{
public:
	~W3DShadowGeometryManager(void);

	Int Load_Geom(RenderObjClass *robj, const char *name);
	W3DShadowGeometry *Peek_Geom(const char *name);
	Bool Add_Geom(W3DShadowGeometry *geom);
	void Free_All_Geoms(void);

private:
	HashTableClass *GeomPtrTable;
	HashTableClass *MissingGeomTable;
};

class W3DVolumetricShadowManager
{
public:
	void reset(void);
	void invalidateCachedLightPositions(void);

protected:
	void renderStencilShadows(void);

private:
	W3DVolumetricShadow *m_shadowList;
	W3DVolumetricShadowRenderTask *m_dynamicShadowVolumesToRender;
	W3DShadowGeometryManager *m_geometryManager;
};

extern W3DVolumetricShadowManager *TheW3DVolumetricShadowManager; // VA 0x00DEBCD8, set by W3DShadowManager's ctor 0x0009A710

#endif
