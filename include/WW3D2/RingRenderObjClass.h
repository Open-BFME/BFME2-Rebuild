// RingRenderObjClass.h: WW3D2's ring render object (Zero Hour's ringobj.h). Only the members recovered so far are
// declared; Get_Cost reports the polygon count.
#pragma once
#ifndef BFME2_RINGRENDEROBJCLASS_H
#define BFME2_RINGRENDEROBJCLASS_H

#include "WW3D2/RenderObjClass.h"

class RingRenderObjClass : public RenderObjClass
{
public:
	virtual float Get_Cost() const;								// slot 76: 0x00167F48
};

#endif
