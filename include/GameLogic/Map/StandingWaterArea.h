// StandingWaterArea.h: a standing-water area's cached depth-colouring texture (GameLogic/Map/StandingWaterArea.cpp).
// Only the members the depth texture loader touches are laid out; the rest of the class is still padding.
#pragma once
#ifndef BFME2_STANDINGWATERAREA_H
#define BFME2_STANDINGWATERAREA_H

#include "Common/AsciiString.h"

class StandingWaterArea
{
public:
	unsigned char *getDepthColoringTexturePixels(int *outWidth, int *outHeight);

private:
	unsigned char m_pad00[0x8C];
	AsciiString m_depthTextureName;			// +0x8C
	int m_depthTextureWidth;				// +0x90
	int m_depthTextureHeight;				// +0x94
	unsigned char *m_depthTexturePixels;	// +0x98
	bool m_reloadDepthTexture;				// +0x9C
	unsigned char m_pad9D[0x3F];
};

typedef char StandingWaterAreaSize[(sizeof(StandingWaterArea) == 0xDC) ? 1 : -1];

#endif
