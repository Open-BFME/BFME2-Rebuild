// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// BTIntersectStruct.h: the scratchpad record of the OBBox-triangle Intersection_Test (Zero Hour keeps it local to
// colmathobbtri.cpp). Retail emits the inline constructor out of line in that unit.
#pragma once
#ifndef BFME2_BTINTERSECTSTRUCT_H
#define BFME2_BTINTERSECTSTRUCT_H

#include "WWMath/Vector3.h"
#include "WWMath/OBBoxClass.h"
#include "WWMath/TriClass.h"

/**
** BTIntersectStruct
** Scratchpad variables for the OBBox-Triangle intersection functions.  One instance
** of this structure will be used for all of the local variables and its pointer will be
** handed of to various inline functions for the axis tests.
** Note that much of the code needs the un-normalized triangle normal.  For this reason,
** I have to compute N rather than copying it from the triangle.  (commenting this to
** avoid re-generating a difficult to find bug that I had)
*/
struct BTIntersectStruct
{
	BTIntersectStruct(const OBBoxClass &box,const TriClass &tri) :
		Box(box),
		Tri(tri)
	{
		Vector3::Subtract(*tri.V[0],box.Center,&D);				// vector from center of box to vertex 0
		Vector3::Subtract(*tri.V[1],*tri.V[0],&E[0]);
		Vector3::Subtract(*tri.V[2],*tri.V[0],&E[1]);
		Vector3::Subtract(E[1],E[0],&E[2]);

		A[0].Set(box.Basis[0][0],box.Basis[1][0],box.Basis[2][0]);
		A[1].Set(box.Basis[0][1],box.Basis[1][1],box.Basis[2][1]);
		A[2].Set(box.Basis[0][2],box.Basis[1][2],box.Basis[2][2]);

		Vector3::Cross_Product(E[0],E[1],&N);
	}

	Vector3					D;						// Vector from the center of the box to v0
	float						AE[3][3];			// Dot products of the Basis vectors and edges
	float						AN[3];				// Dot products of the Basis vectors and the normal
	Vector3					AxE[3][3];			// Cross produts of the Basis vectors and edges

	Vector3					A[3];					// basis vectors for the box
	Vector3					E[3];					// edge vectors for the triangle
	Vector3					N;						// normal (NOT normalized!!!)

	Vector3					TestAxis;			// separating axis currently being tested

	const OBBoxClass &	Box;
	const TriClass &		Tri;

private:

	// not implemented
	BTIntersectStruct(const BTIntersectStruct &);
	BTIntersectStruct & operator = (const BTIntersectStruct &);
};
typedef char BTIntersectStructSize[(sizeof(BTIntersectStruct) == 0x110) ? 1 : -1];

#endif
