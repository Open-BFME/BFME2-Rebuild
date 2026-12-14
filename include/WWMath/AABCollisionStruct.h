// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// AABCollisionStruct.h: the working state of WWMath's axis-aligned box sweep test (Zero Hour's colmathaabox.cpp).
// Retail builds it inline in the frame of CollisionMath::Collide(AABoxClass, Vector3, AABoxClass, CastResultStruct *)
// and passes it to the register-convention aab_separation_test.
#pragma once
#ifndef BFME2_AABCOLLISIONSTRUCT_H
#define BFME2_AABCOLLISIONSTRUCT_H

#include "WWMath/AABoxClass.h"
#include "WWMath/Vector3.h"

struct AABCollisionStruct
{
	AABCollisionStruct(const AABoxClass &box0, const Vector3 &move0, const AABoxClass &box1, const Vector3 &move1) :
		StartBad(true),		// Startbad is true until one of the axes clears it
		MaxFrac(0.0f),		// MaxFrac is the longest allowed move so far
		AxisId(-1),		// AxisId will be the axis that allowed the longest move
		Side(0),
		Box0(box0),
		Box1(box1)
	{
		Vector3::Subtract(box1.Center, box0.Center, &C);	// vector from center of box0 to center of box1
		Vector3::Subtract(move1, move0, &M);			// move vector relative to stationary box0
	}

	bool StartBad;			// Inital configuration is intersecting?
	float MaxFrac;			// Longest move allowed so far
	int AxisId;			// Last separating axis
	int Side;			// which side of the interval

	Vector3 C;			// Vector from the center0 to center1
	Vector3 M;			// Move vector relative to stationary box0

	const AABoxClass &Box0;
	const AABoxClass &Box1;

private:
	//not implemented
	AABCollisionStruct(const AABCollisionStruct &);
	AABCollisionStruct &operator=(const AABCollisionStruct &);
};

typedef char AABCollisionStructSize[(sizeof(AABCollisionStruct) == 48) ? 1 : -1];

#endif
