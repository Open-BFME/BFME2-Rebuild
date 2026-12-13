// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DRadar derives from Radar and owns the textures, images and animations used by the minimap.
#pragma once
#ifndef BFME2_W3DRADAR_H
#define BFME2_W3DRADAR_H

#include "Common/Radar.h"
#include "Common/RGBColor.h"
#include "Common/ICoord2D.h"
#include "WW3D2/SurfaceClass.h"
#include "WW3D2/TextureBaseClass.h"
#include "GameClient/W3DSnowManager.h"
#include "WW3D2/ww3dformat.h"
#include "WW3D2/DX8Caps.h"

class Anim2D;
class Image;

// A texture's surface level, as the radar wipes it (class name from the ledger's rows).
class W3DRadarResetSurface : public SurfaceClass
{
public:
	~W3DRadarResetSurface();
	void clear(bool flag);
};

// A texture handle that hands out its surface (class name from the ledger's rows).
class CursorTextureSlot : public BfmeResetTextureRef
{
public:
	W3DRadarResetSurface Get_Surface_Level();
	W3DRadarResetSurface Get_Surface_Level(int level);
	void FillLevelSurfaces();
};

// The device caps as the radar's texture format search asks them (class name from the ledger's rows).
class W3DRadarFormatCaps : public DX8Caps
{
public:
	bool supportTextureFormat(WW3DFormat format);
};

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
	virtual void setShroudLevel(Int shroudX, Int shroudY, CellShroudStatus setting);	// slot 9
	virtual void clearShroud();							// slot 10
	virtual void reset();								// subsystem slot 2: resets the base, wipes the textures and redraws the terrain and shroud
	// Rebuilds the view box (the camera's four screen corners as radar offsets) from the current camera.
	void reconstructViewBox();

protected:
	void initializeTextureFormats();					// picks the first format the device supports for each radar texture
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
	CursorTextureSlot m_terrainTexture;
	TextureClass m_mapPictureTexture;
	WW3DFormat m_overlayTextureFormat;
	Image *m_overlayImage;
	CursorTextureSlot m_overlayTexture;
	WW3DFormat m_shroudTextureFormat;
	Image *m_shroudImage;
	CursorTextureSlot m_shroudTexture;
	WW3DFormat m_borderShroudTextureFormat;
	Image *m_borderShroudImage;
	CursorTextureSlot m_borderShroudTexture;
	Int m_textureWidth;
	Int m_textureHeight;
	UnsignedInt m_reserved;
	Anim2D *m_radarIcons[11];
	Bool m_reconstructViewBox;
	unsigned char m_pad14D5[3];
	Real m_viewAngle;
	Real m_viewZoom;
	Coord2D m_viewBox[4];
};

#endif
