// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// ShaderBlend.h: one entry of ShaderClass::Apply's blend tables (Zero Hour's shader.cpp): the D3D blend function and
// whether it needs source alpha.
#pragma once
#ifndef BFME2_SHADERBLEND_H
#define BFME2_SHADERBLEND_H

#include <d3d9.h>

struct Blend
{
	Blend(D3DBLEND f, bool a) : func(f), useAlpha(a) {}
	D3DBLEND func;
	bool useAlpha;
};

#endif
