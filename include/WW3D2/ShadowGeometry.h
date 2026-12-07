#pragma once
#include "WWMath/Vector3.h"

// Container for shadow volume vertices and triangle indices.
struct Geometry {
	~Geometry();
	int Create(int numVertices, int numPolygons);
	unsigned short *GetPolygonIndex(long polyId, short *indexList) const;
	int SetPolygonIndex(long polyId, short *indexList);
	const Vector3 *SetVertex(int vertId, const Vector3 *vertex);

	Vector3 *m_verts;
	unsigned short *m_indices;
	int m_numPolygon;
	int m_numVertex;
	int m_numActivePolygon;
	int m_numActiveVertex;
};
