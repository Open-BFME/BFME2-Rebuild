// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// render2d.h: WW3D2's two-dimensional renderer. Only the members with a proven
// caller are declared; the layout is not described here.
#pragma once
#ifndef BFME2_RENDER2D_H
#define BFME2_RENDER2D_H

class Vector2;

class Render2DClass
{
public:
	void Add_Tri(const Vector2 &v0, const Vector2 &v1, const Vector2 &v2,
		const Vector2 &uv0, const Vector2 &uv1, const Vector2 &uv2, unsigned long color);
};

#endif
