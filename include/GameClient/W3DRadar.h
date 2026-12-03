// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DRadar derives from Radar and owns the textures, images and animations used by the minimap.
#pragma once
#ifndef BFME2_W3DRADAR_H
#define BFME2_W3DRADAR_H

#include "Common/Radar.h"
#include "Common/RGBColor.h"
#include "Common/ICoord2D.h"
#include "GameClient/BfmeResetTextureRef.h"
#include "WW3D2/ww3dformat.h"

class Anim2D;
class Image;

struct RadarPingName
{
	enum Event
	{
		INFORMATION,
		GENERIC,
		UPGRADE,
		ATTACK,
		BEACON = 6
	};

	Event event;
	const char *name;
};

class W3DRadar : public Radar
{
public:
	virtual void refreshTerrain(TerrainLogic *terrain);	// slot 4: refreshes the base, then rebuilds the terrain texture

protected:
	void buildTerrainTexture(TerrainLogic *terrain);	// 0x0004FAFF


	// The pixel on screen of a radar cell: the radar window's upper left plus the cell scaled to its size (the grid is 128 x 128).
	void radarToPixel(const ICoord2D *radar, ICoord2D *pixel, Int radarUpperLeftX, Int radarUpperLeftY, Int radarWidth, Int radarHeight);
	void radarToPixel(const Coord2D *radar, Coord2D *pixel, Int radarUpperLeftX, Int radarUpperLeftY, Int radarWidth, Int radarHeight);

	// Lightens a cell colour above the middle height and darkens it below (hi / mid / lo are the map's height thirds).
	void interpolateColorForHeight(RGBColor *color, Real height, Real hiZ, Real midZ, Real loZ);

	void deleteResources();

private:
	Bool m_terrainTextureDirty;
	WW3DFormat m_terrainTextureFormat;
	Image *m_terrainImage;
	BfmeResetTextureRef m_terrainTexture;
	BfmeResetTextureRef m_mapPictureTexture;
	WW3DFormat m_overlayTextureFormat;
	Image *m_overlayImage;
	BfmeResetTextureRef m_overlayTexture;
	WW3DFormat m_shroudTextureFormat;
	Image *m_shroudImage;
	BfmeResetTextureRef m_shroudTexture;
	WW3DFormat m_borderShroudTextureFormat;
	Image *m_borderShroudImage;
	BfmeResetTextureRef m_borderShroudTexture;
	Int m_textureWidth;
	Int m_textureHeight;
	UnsignedInt m_reserved;
	Anim2D *m_radarIcons[11];
};

#endif
