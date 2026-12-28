// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#ifndef BFME2_TRIANGLESIDE_H
#define BFME2_TRIANGLESIDE_H

#include "WWLib/HashTemplateClass.h"
#include "WWMath/Vector3.h"

// A mesh edge whose endpoints are ordered by the hashes of their coordinate bits.
struct TriangleSide
{
	TriangleSide() {}
	TriangleSide(const Vector3 &l1, const Vector3 &l2);
	bool operator==(const TriangleSide &s);

	Vector3 loc1;
	Vector3 loc2;
};

// The polygon that first used a mesh edge, and the edge's vertex indices.
struct SideIndexInfo
{
	SideIndexInfo() : vidx1(0), vidx2(0), polygon_index(0) {}

	unsigned short vidx1;
	unsigned short vidx2;
	unsigned polygon_index;
};

// The tables Init_For_NPatch_Rendering fills. Declared only: their names are Zero Hour's and unproven.
extern HashTemplateClass<Vector3, unsigned> LocationHash;
extern HashTemplateClass<Vector3, unsigned> DuplicateLocationHash;
extern HashTemplateClass<TriangleSide, SideIndexInfo> SideHash;

#endif
