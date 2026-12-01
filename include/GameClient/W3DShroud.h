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

protected:
	Int m_numCellsX;							// +0x00
	Int m_numCellsY;							// +0x04
	Byte m_unk08[0x10];							// +0x08
	UnsignedShort *m_finalFogData;				// +0x18
	Byte m_unk1C[0x1C];							// +0x1C
	UnsignedByte *m_currentFogData;				// +0x38
};

// BFME 2's taint overlay: the shroud's layout with 32-bit texels (retail 0x00073816..0x000743C2).
class W3DTaint
{
public:
	void setBorderTaintLevel(UnsignedByte level);
	void fillTaintData(UnsignedByte level);

protected:
	Int m_numCellsX;							// +0x00
	Int m_numCellsY;							// +0x04
	Byte m_unk08[0x10];							// +0x08
	UnsignedInt *m_finalTaintData;				// +0x18
	Byte m_unk1C[0x19];							// +0x1C
	Bool m_clearDstTexture;						// +0x35
	UnsignedByte m_borderTaintLevel;			// +0x36
	UnsignedByte *m_currentTaintData;			// +0x38
};

#endif
