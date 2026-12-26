// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DShroud.h: the shroud (fog of war) texture owner (Zero Hour's W3DShroud.h, Mark Wilczynski).
// Target facts (retail game.dat): getShroudLevel 0x00072988 reads the cell counts at +0 and +4 and the 16-bit texel data
// pointer at +0x18; ReAcquireResources 0x000728F0 creates the texture at +0x1C
// (TextureBaseClass) with the width and height at +0x20/+0x24 and sets a flag byte at +0x35.
#pragma once
#ifndef BFME2_W3DSHROUD_H
#define BFME2_W3DSHROUD_H

#include "Common/GameType.h"
#include "WW3D2/MaterialPassClass.h"

// Retail 0x0006E29F installs table 0x007C6244 and clears the bool at +0x38.
class W3DShroudMaterialPassClass : public MaterialPassClass
{
public:
	W3DShroudMaterialPassClass(void) : m_isTransparentObjectPass(false) {}
	virtual void Install_Materials(void) const;
	virtual void UnInstall_Materials(void) const;
	void enableTransparentObjectPass(bool enable) { m_isTransparentObjectPass = enable; }

protected:
	bool m_isTransparentObjectPass;
};

class W3DShroud
{
public:
	UnsignedByte getShroudLevel(Int x, Int y);
	void fillShroudData(UnsignedByte level);
	Int getObjectShroudStatus() const { return m_objectShroudStatus; }
	Real getCellWidth() const { return m_cellWidth; }		// world-space width (x) of each shroud cell
	Real getCellHeight() const { return m_cellHeight; }	// world-space height (y) of each shroud cell
	Int getTextureWidth() const { return m_dstTextureWidth; }
	Int getTextureHeight() const { return m_dstTextureHeight; }
	Real getDrawOriginX() const { return m_drawOriginX; }	// world-space origin of the first pixel in the shroud texture
	Real getDrawOriginY() const { return m_drawOriginY; }

protected:
	Int m_numCellsX;							// +0x00
	Int m_numCellsY;							// +0x04
	Byte m_unk08[8];							// +0x08
	Real m_cellWidth;							// +0x10 init 0x00072B72 stores its worldCellSizeX here
	Real m_cellHeight;							// +0x14 and worldCellSizeY here
	UnsignedShort *m_finalFogData;				// +0x18
	Byte m_unk1C[4];							// +0x1C
	Int m_dstTextureWidth;						// +0x20
	Int m_dstTextureHeight;						// +0x24
	Byte m_unk28[4];							// +0x28
	Real m_drawOriginX;							// +0x2C
	Real m_drawOriginY;							// +0x30
	Byte m_unk34[4];							// +0x34
	UnsignedByte *m_currentFogData;				// +0x38
	Byte m_unk3C[8];							// +0x3C
	Int m_objectShroudStatus;					// +0x44
};

// BFME 2's taint overlay: the shroud's layout with 32-bit texels (retail 0x00073816..0x000743C2).
class W3DTaint
{
public:
	void setBorderTaintLevel(UnsignedByte level);
	void fillTaintData(UnsignedByte level);
	Real getCellWidth() const { return m_cellWidth; }
	Real getCellHeight() const { return m_cellHeight; }
	Int getTextureWidth() const { return m_textureWidth; }
	Int getTextureHeight() const { return m_textureHeight; }
	Real getDrawOriginX() const { return m_drawOriginX; }
	Real getDrawOriginY() const { return m_drawOriginY; }

protected:
	Int m_numCellsX;							// +0x00
	Int m_numCellsY;							// +0x04
	Byte m_unk08[8];							// +0x08
	Real m_cellWidth;							// +0x10
	Real m_cellHeight;							// +0x14
	UnsignedInt *m_finalTaintData;				// +0x18
	Byte m_unk1C[4];							// +0x1C
	Int m_textureWidth;							// +0x20
	Int m_textureHeight;						// +0x24
	Byte m_unk28[4];							// +0x28
	Real m_drawOriginX;							// +0x2C
	Real m_drawOriginY;							// +0x30
	Byte m_unk34[1];							// +0x34
	Bool m_clearDstTexture;						// +0x35
	UnsignedByte m_borderTaintLevel;			// +0x36
	UnsignedByte *m_currentTaintData;			// +0x38
};

#endif
