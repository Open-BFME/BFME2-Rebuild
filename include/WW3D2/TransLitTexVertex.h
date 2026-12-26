// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// The transformed, lit and textured vertex of the full-screen quads. Zero Hour repeats this struct inside the functions
// of W3DShaderManager.cpp; W3DShaderManager::drawViewport writes it with a stride of 0x1C.
#pragma once
#ifndef BFME2_TRANSLITTEXVERTEX_H
#define BFME2_TRANSLITTEXVERTEX_H

#include <d3dx9math.h>

struct _TRANS_LIT_TEX_VERTEX
{
	D3DXVECTOR4 p;
	DWORD color;	// diffuse color
	float u;
	float v;
};

#endif
