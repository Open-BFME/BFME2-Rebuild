// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DShroud.h: the shroud (fog of war) texture owner (Zero Hour's W3DShroud.h, Mark Wilczynski).
// Target facts (retail game.dat): getShroudLevel 0x00072988 reads the cell counts at +0 and +4 and the 16-bit texel data
// pointer at +0x18; ReAcquireResources 0x000728F0 reads a texture handle at +0x1C (TextureBaseClass), its source and pitch
// words at +0x20/+0x24 and sets a flag byte at +0x35. The bytes between are not read by the rows written.
#pragma once
#ifndef BFME2_W3DSHROUD_H
#define BFME2_W3DSHROUD_H

#include "Common/GameType.h"
#include "WW3D2/MaterialPassClass.h"
#include "WW3D2/TextureAsset.h"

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
	TextureAsset getShroudTexture(void) const;

	Int m_numCellsX;
	Int m_numCellsY;
	Int m_numMaxVisibleCellsX;
	Int m_numMaxVisibleCellsY;
	Real m_cellWidth;
	Real m_cellHeight;
	UnsignedShort *m_finalFogData;
	TextureAsset m_pDstTexture;
	Int m_srcTextureWidth;
	Int m_srcTextureHeight;
	Int m_unk28;
	Real m_drawOriginX;
	Real m_drawOriginY;
};

#endif
