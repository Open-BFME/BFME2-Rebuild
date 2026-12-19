// RingRenderObjClass.h: WW3D2's ring render object (Zero Hour's ringobj.h). Only the members recovered so far are
// declared; Get_Cost reports the polygon count.
#pragma once
#ifndef BFME2_RINGRENDEROBJCLASS_H
#define BFME2_RINGRENDEROBJCLASS_H

#include <stddef.h>
#include "WW3D2/RenderObjClass.h"
#include "WWMath/Vector2.h"

class RingRenderObjClass : public RenderObjClass
{
public:
	virtual float Get_Cost() const;								// slot 76: 0x00167F48

	const Vector2 &Get_Inner_Extent() const;					// 0x0040C943

	// +0xC4..+0x1CC not recovered. Get_Name 0x0045A218 returns +0x194, Zero Hour's Name[32]; its two
	// Vector3 extents follow, which puts InnerExtent at +0x1CC.
	UnsignedByte m_unk0xC4[0x1CC - 0xC4];
	Vector2 InnerExtent;										// +0x1CC
};

typedef char RingRenderObjClassInnerExtentOffset[(offsetof(RingRenderObjClass, InnerExtent) == 0x1CC) ? 1 : -1];

#endif
