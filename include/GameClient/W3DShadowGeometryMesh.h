// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once

#include "Common/GameType.h"
#include "WWMath/Vector3i.h"

template <class T> class ShareBufferClass;
class Vector3;
class W3DShadowGeometry;
class W3DVolumetricShadow;

struct NeighborEdge
{
	Short neighborIndex;
	Short neighborEdgeIndex[2];
};

const Int MAX_POLYGON_NEIGHBORS = 3;

struct PolyNeighbor
{
	Short myIndex;
	Byte status;
	NeighborEdge neighbor[MAX_POLYGON_NEIGHBORS];
};

class W3DShadowGeometryMesh
{
	friend class W3DShadowGeometry;
	friend class W3DVolumetricShadow;

public:
	void buildPolygonNeighbors();

protected:
	PolyNeighbor *GetPolyNeighbor(Int polyIndex);

	ShareBufferClass<TriIndex> *m_polygonBuffer;
	ShareBufferClass<Vector3> *m_vertexBuffer;
	const Vector3 *m_verts;
	Int m_meshRobjIndex;
	Vector3 *m_polygonNormals;
	Int m_numVerts;
	Int m_numSourceVerts;
	Int m_numPolygons;
	UnsignedShort *m_parentVerts;
	PolyNeighbor *m_polyNeighbors;
	Int m_numPolyNeighbors;
	W3DShadowGeometry *m_parentGeometry;
	Bool m_isSkinned;
};
