// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DRadar.h: the W3D radar (Zero Hour's W3DRadar.h, Mark Wilczynski), derived from Radar. Target facts (retail game.dat): Radar is
// 0x1464 bytes; the texture formats W3DRadar keeps start at +0x1468 (initializeTextureFormats 0x0004D855 stores the terrain, overlay
// and shroud formats). W3DRadar keeps four sets of a format, an image and a texture, then the texture size and eleven further images.
// Only the members up to those images are declared; the other virtual overrides, the constructor and the later members come with
// the rows that read them.
#pragma once
#ifndef BFME2_W3DRADAR_H
#define BFME2_W3DRADAR_H

#include "Common/Radar.h"
#include "Common/RGBColor.h"
#include "Common/ICoord2D.h"
#include "WW3D2/SurfaceClass.h"
#include "WW3D2/TextureBaseClass.h"

class Image;

// A texture handle that can be emptied (class name from the ledger's rows).
struct BfmeResetTextureRef : public TextureClass
{
	void clear();											// releases the texture and empties the handle
};

// A texture's surface level, as the radar wipes it (class name from the ledger's rows).
class W3DRadarResetSurface : public SurfaceClass
{
public:
	~W3DRadarResetSurface();								// the surface class's destructor (declared so no copy is emitted here)
	void clear(bool flag);
};

// A texture handle that hands out its surface (class name from the ledger's rows).
class CursorTextureSlot : public BfmeResetTextureRef
{
public:
	W3DRadarResetSurface Get_Surface_Level();
};

class W3DRadar : public Radar
{
public:
	virtual void refreshTerrain(TerrainLogic *terrain);		// slot 4
	virtual void clearShroud();								// slot 10

protected:
	void deleteResources();
	void buildTerrainTexture(TerrainLogic *terrain);

	// The pixel on screen of a radar cell: the radar window's upper left plus the cell scaled to its size (the grid is 128 x 128).
	void radarToPixel(const ICoord2D *radar, ICoord2D *pixel, Int radarUpperLeftX, Int radarUpperLeftY, Int radarWidth, Int radarHeight);

	// Lightens a cell colour above the middle height and darkens it below (hi / mid / lo are the map's height thirds).
	void interpolateColorForHeight(RGBColor *color, Real height, Real hiZ, Real midZ, Real loZ);

	Bool m_unknownFlag;									// (role not evidenced)
	Int m_terrainTextureFormat;								// a WW3DFormat
	Image *m_terrainImage;
	CursorTextureSlot m_terrainTexture;
	CursorTextureSlot m_alternateTerrainTexture;			// (role-inferred name)
	Int m_overlayTextureFormat;								// a WW3DFormat
	Image *m_overlayImage;
	CursorTextureSlot m_overlayTexture;
	Int m_shroudTextureFormat;								// a WW3DFormat
	Image *m_shroudImage;
	CursorTextureSlot m_shroudTexture;						// setShroudLevel draws into it
	Int m_clearedTextureFormat;								// a WW3DFormat (fourth set: role not evidenced)
	Image *m_clearedImage;
	CursorTextureSlot m_clearedTexture;						// the one clearShroud wipes
	Int m_textureWidth;
	Int m_textureHeight;
	Int m_unknownValue;
	Image *m_extraImages[11];								// (role not evidenced)
};

#endif
