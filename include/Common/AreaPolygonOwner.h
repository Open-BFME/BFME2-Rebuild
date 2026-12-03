// AreaPolygonOwner.h: the object that wraps an elevated polygon at +0x08. Every edit forwards to the polygon and then
// calls the virtual at slot 0x30 so the owner can react to the change.
#pragma once
#ifndef BFME2_AREAPOLYGONOWNER_H
#define BFME2_AREAPOLYGONOWNER_H

#include "Common/AreaPolygon.h"
#include "Common/GameType.h"

class Matrix3D;

class AreaPolygonOwner
{
public:
	virtual ~AreaPolygonOwner();									// slot 0x00
	virtual void addPoint(const BfmeE8 &point);					// slot 0x04
	virtual void setPoint(Int index, const BfmeE8 &point);		// slot 0x08
	virtual void insertPoint(Int index, const BfmeE8 &point);	// slot 0x0C
	virtual void deletePoint(Int index);						// slot 0x10
	virtual void clear();										// slot 0x14
	virtual void setElevation(Int elevation);					// slot 0x18
	virtual void assign(const ElevatedAreaPolygon &polygon);	// slot 0x1C
	virtual void translate(const Rva0030B72CPoint *offset);		// slot 0x20
	virtual void scale(Real factor);							// slot 0x24
	virtual void transform(const Matrix3D &matrix);				// slot 0x28
	virtual void swap(ElevatedAreaPolygon *polygon);			// slot 0x2C
	virtual void polygonChanged() = 0;							// slot 0x30

	UnsignedByte m_unk0x04[4];									// +0x04
	ElevatedAreaPolygon m_polygon;								// +0x08
};

#endif
