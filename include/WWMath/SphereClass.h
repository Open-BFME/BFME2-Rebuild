// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// SphereClass.h: WWMath's bounding sphere (WWVegas/WWMath/sphere.h).
// Target facts: Center (Vector3) +0, Radius +0xC: Init 0x00069146 copies the
// centre's three words and stores the radius at +0xC; Null3DObjClass's
// Get_Obj_Space_Bounding_Sphere 0x00180FE0 zeroes +0..+8 and sets +0xC.
// Inline as in WWMath: Init and Transform 0x0019AF20 exist in retail only as uncalled copies, while the
// compiler left the calls to Add_Sphere 0x0019BE00 in place; Re_Center 0x0006F400 is out of line in
// W3DScene.cpp. Only the members with a verified plain body are declared.
#pragma once
#ifndef BFME2_SPHERECLASS_H
#define BFME2_SPHERECLASS_H

#include "WWMath/Vector3.h"
#include "WWMath/Matrix3D.h"

class SphereClass
{
public:
	SphereClass() {}
	SphereClass(const Vector3 &center, float radius) { Init(center, radius); }
	// Bounding sphere of a vertex array (Graphics Gems I page 301): the maximally
	// separated axis pair seeds the sphere, then a second pass grows it to contain
	// the remaining vertices. RoadSegment::SetVertexBuffer builds its bounds with it.
	SphereClass(const Vector3 *Position, const int VertCount);

	void Init(const Vector3 &pos, float radius) { Center = pos; Radius = radius; }
	void Add_Sphere(const SphereClass &s);							// 0x0019BE00 (inline; retail's callers call the copy)
	void Transform(const Matrix3D &tm);							// 0x0019AF20
	void Re_Center(const Vector3 &center);						// 0x0006F400

	Vector3 Center;		// 0x0
	float Radius;		// 0xC
};
// SIZE 0x10
// Zero Hour's sphere.h bodies, except that Add_Sphere computes the difference of the centres once.
// HLodClass::Update_Obj_Space_Bounding_Volumes and CompositeRenderObjClass's call Add_Sphere; the first expands Transform.
inline void SphereClass::Add_Sphere(const SphereClass &s)
{
	if (s.Radius == 0.0f) return;

	Vector3 diff = s.Center - Center;
	float dist = diff.Length();
	if (dist == 0.0f) {
		Radius = (Radius > s.Radius) ? Radius : s.Radius;
		return;
	}

	float rnew = (dist + Radius + s.Radius) / 2.0f;

	// If rnew is smaller than either of the two sphere radii (it can't be smaller than both of them), the smaller
	// sphere is inside the larger and the result is the larger sphere.
	if (rnew < Radius) {
		// The existing sphere is the result - do nothing.
	} else {
		if (rnew < s.Radius) {
			// The new sphere is the result:
			Init(s.Center, s.Radius);
		} else {
			// Neither sphere is completely inside the other, so rnew is the new radius - calculate the new center
			float lerp = (rnew - Radius) / dist;
			Vector3 center = diff * lerp + Center;
			Init(center, rnew);
		}
	}
}

inline void SphereClass::Transform(const Matrix3D &tm)
{
	// warning, assumes Orthogonal matrix
	tm.mulVector3(Center, Center);
}

typedef char SphereClassSize[(sizeof(SphereClass) == 0x10) ? 1 : -1];

#endif
