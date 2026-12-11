// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#ifndef BFME2_GEOMETRYCOLLISION_H
#define BFME2_GEOMETRYCOLLISION_H

#include "Common/Geometry.h"
#include "Common/Coord2D.h"
#include "Common/Coord3D.h"

struct ShapeCollisionInfo
{
	ShapeCollisionInfo(const GeometryShape &shape, const Coord3D &position, Real angle) :
		m_shape(shape), m_position(position), m_angle(angle)
	{
	}

	GeometryShape m_shape;
	Coord3D m_position;
	Real m_angle;
};

class OrientedBox2D
{
public:
	Bool isWithinDistance(const Coord3D *point, Real radius) const;

	Coord2D m_center;
	Coord2D m_axisX;
	Coord2D m_axisY;
	Real m_halfExtentX;
	Real m_halfExtentY;
};

Bool circleIntersectsCircle(const ShapeCollisionInfo *a, const ShapeCollisionInfo *b);

#endif
