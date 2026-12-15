// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DScreenBWZoomFilter.h: the black-and-white screen filters (W3DDevice/GameClient/W3DShader/W3DScreenBWZoomFilter.cpp).
// Only init is declared of ScreenBWFilterDOT3's virtual table so far, so it must not be constructed from this header.
#pragma once
#ifndef BFME2_W3DSCREENBWZOOMFILTER_H
#define BFME2_W3DSCREENBWZOOMFILTER_H

#include "GameClient/W3DShaderManager.h"

// Zero Hour's black-and-white filter for cards without pixel shaders; shares ScreenBWFilter's fade state.
class ScreenBWFilterDOT3 : public ScreenBWFilter
{
public:
	virtual Int init(void);
};

extern ScreenBWFilterDOT3 screenBWFilterDOT3;

#endif
