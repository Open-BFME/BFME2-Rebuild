// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// TileData.h: the terrain tile bitmap (W3DDevice/GameClient/TileData.h in Zero Hour). Retail's tile is 16 bits per pixel
// (RGB555): the 64 x 64 base level is 0x2000 bytes at +0x08 and the six mip levels follow it (constructor 0x00111850,
// updateMips 0x00111883, the table of offsets in 0x00111A05).
// Target facts:
//  - base RefCountClass (vftable 0x00BC650C: Delete_This, scalar deleting destructor); TileData's own vftable is 0x00BCFAC0
//    (Delete_This 0x0006CE57 then the scalar deleting destructor 0x00111867); the destructor 0x0011172A stores TileData's
//    vptr, releases the counted pointer at +0x2AB4 and puts RefCountClass's vptr back.
//  - the pointer at +0x2AB4 is a reference-counted object (count at +4, Delete_This in slot 0): 0x00111772 returns it after an
//    Add_Ref, 0x0011178B replaces it (Add_Ref on the new one, Release_Ref on the old one), 0x00111784 returns it as it is.
//    The map spells its class GapCounted.
//  - sizes: the mip levels are 32, 16, 8, 4, 2 and 1 pixels wide, at +0x2008, +0x2808, +0x2A08, +0x2A88, +0x2AA8, +0x2AB0.
#pragma once
#ifndef BFME2_TILEDATA_H
#define BFME2_TILEDATA_H

#include "Common/GameType.h"
#include "Common/ICoord2D.h"
#include "WWLib/RefCountClass.h"

struct TBlendTileInfo
{
	Int blendNdx;
	UnsignedByte horiz;
	UnsignedByte vert;
	UnsignedByte rightDiagonal;
	UnsignedByte leftDiagonal;
	UnsignedByte inverted;
	UnsignedByte longDiagonal;
	Int customBlendEdgeClass;
};

class WorldHeightMap;

class TileData : public RefCountClass
{
	friend class WorldHeightMap;

protected:
	union {
		UnsignedShort m_tileData[64 * 64];			// +0x08 RGB555, the 64 x 64 base level
		UnsignedByte m_tileDataBytes[64 * 64 * 2];
	};
	union {
		UnsignedShort m_tileDataMip32[32 * 32];		// +0x2008
		UnsignedByte m_tileDataMip32Bytes[32 * 32 * 2];
	};
	union {
		UnsignedShort m_tileDataMip16[16 * 16];		// +0x2808
		UnsignedByte m_tileDataMip16Bytes[16 * 16 * 2];
	};
	union {
		UnsignedShort m_tileDataMip8[8 * 8];		// +0x2A08
		UnsignedByte m_tileDataMip8Bytes[8 * 8 * 2];
	};
	union {
		UnsignedShort m_tileDataMip4[4 * 4];		// +0x2A88
		UnsignedByte m_tileDataMip4Bytes[4 * 4 * 2];
	};
	union {
		UnsignedShort m_tileDataMip2[2 * 2];		// +0x2AA8
		UnsignedByte m_tileDataMip2Bytes[2 * 2 * 2];
	};
	union {
		UnsignedShort m_tileDataMip1[1 * 2];		// +0x2AB0 (one pixel, padded to the next dword)
		UnsignedByte m_tileDataMip1Bytes[1 * 2 * 2];
	};
	RefCountClass *m_gapCounted;				// +0x2AB4
	ICoord2D m_tileLocationInTexture;			// +0x2AB8

public:
	TileData();									// 0x00111850
	virtual ~TileData();

	UnsignedShort *getDataPtr() { return m_tileData; }
	const ICoord2D &getTileLocationInTexture() const { return m_tileLocationInTexture; }
	RefCountClass *getGapCountedRef();			// 0x00111772: the counted pointer, with a reference added
	RefCountClass *getGapCounted() const;		// 0x00111784
	void setGapCounted(RefCountClass *object);	// 0x0011178B
	void updateMips();
	void setFromRgba(const UnsignedByte *src, Int srcPitch);	// 0x00111A05: fills every level from 64 x 64 BGRA pixels, srcPitch bytes a row
	UnsignedByte *getRGBDataForWidth(Int width);
	bool hasRGBDataForWidth(int width);			// (Zero Hour's name; the width of one of the seven mip levels, 64 down to 1)
};
// SIZE 0x2AC0
typedef char TileDataSize[(sizeof(TileData) == 0x2AC0) ? 1 : -1];

#endif
