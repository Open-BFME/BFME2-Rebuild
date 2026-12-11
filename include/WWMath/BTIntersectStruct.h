// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#ifndef BFME2_BTINTERSECTSTRUCT_H
#define BFME2_BTINTERSECTSTRUCT_H

#include "WWMath/OBBoxClass.h"
#include "WWMath/TriClass.h"

// Scratch state for separating-axis tests between an oriented box and a triangle.
struct BTIntersectStruct
{
	BTIntersectStruct(const OBBoxClass &box, const TriClass &tri) :
		Box(box),
		Tri(tri)
	{
		Vector3::Subtract(*tri.V[0], box.Center, &D);
		Vector3::Subtract(*tri.V[1], *tri.V[0], &E[0]);
		Vector3::Subtract(*tri.V[2], *tri.V[0], &E[1]);
		Vector3::Subtract(E[1], E[0], &E[2]);
		A[0].Set(box.Basis[0][0], box.Basis[1][0], box.Basis[2][0]);
		A[1].Set(box.Basis[0][1], box.Basis[1][1], box.Basis[2][1]);
		A[2].Set(box.Basis[0][2], box.Basis[1][2], box.Basis[2][2]);
		Vector3::Cross_Product(E[0], E[1], &N);
	}

	Vector3 D; // From the box center to the first triangle vertex.
	float AE[3][3]; // Box basis projected onto triangle edges.
	float AN[3]; // Box basis projected onto the triangle normal.
	Vector3 AxE[3][3]; // Cross products of box basis and triangle edges.
	Vector3 A[3];
	Vector3 E[3];
	Vector3 N; // Unnormalized triangle normal.
	Vector3 TestAxis;
	const OBBoxClass &Box;
	const TriClass &Tri;

private:
	BTIntersectStruct(const BTIntersectStruct &);
	BTIntersectStruct &operator=(const BTIntersectStruct &);
};

typedef char BTIntersectStructSize[(sizeof(BTIntersectStruct) == 272) ? 1 : -1];

#endif
