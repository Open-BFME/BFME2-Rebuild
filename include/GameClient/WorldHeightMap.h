// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// WorldHeightMap.h: terrain height grid and cell flip-state storage.
#pragma once
#ifndef BFME2_WORLDHEIGHTMAP_H
#define BFME2_WORLDHEIGHTMAP_H

#include <stddef.h>
#include <vector>
#include "Common/GameType.h"
#include "Common/ICoord2D.h"
#include "GameClient/TileData.h"
#include "WWLib/RefCountClass.h"

// World units per height-map cell along X and Y (Zero Hour keeps it in MapObject.h).
#define MAP_XY_FACTOR (10.0f)

struct DataChunkInfo;
class DataChunkInput;

struct TargaHeader
{
	UnsignedByte idLength;
	UnsignedByte colorMapType;
	UnsignedByte imageType;
	UnsignedByte colorMapSpecification[5];
	UnsignedShort xOrigin;
	UnsignedShort yOrigin;
	UnsignedShort width;
	UnsignedShort height;
	UnsignedByte pixelDepth;
	UnsignedByte descriptor;
};

class InputStream
{
public:
	virtual Int read(UnsignedByte *buffer, Int numBytes) = 0;
};

class WorldHeightMap : public RefCountClass
{
public:
	WorldHeightMap();
	virtual ~WorldHeightMap();
	virtual bool parseBlendTileData(DataChunkInput &file, DataChunkInfo *info);
	static Int countTiles(InputStream *stream, Bool *halfTile = 0);

	UnsignedShort getHeight(Int xIndex, Int yIndex) const;
	void setHeight(Int xIndex, Int yIndex, UnsignedShort height);
	Bool getFlipState(Int xIndex, Int yIndex) const;

	Int getXExtent() const { return m_width; }
	Int getYExtent() const { return m_height; }
	Int getBorderSize() const { return m_borderSize; }
	Int getDataSize() const { return m_dataSize; }
	UnsignedShort *getDataPtr() const { return m_data; }
	Bool setDrawOrg(Int xOrg, Int yOrg);

	enum
	{
		STRETCH_DRAW_WIDTH = 65,
		STRETCH_DRAW_HEIGHT = 65
	};

	Int m_width;
	Int m_height;
	Int m_borderSize;
	std::vector<ICoord2D> m_boundaries;
	Int m_dataSize;
	UnsignedShort *m_data;
	std::vector<UnsignedByte> m_cellFlipState;
	Int m_flipStateWidth;
	UnsignedByte m_unk0x38[0x120A8];
	Int m_drawOriginX;
	Int m_drawOriginY;
	Int m_drawWidthX;
	Int m_drawHeightY;

	static TileData *m_alphaTiles[12];

	UnsignedByte *getRGBAlphaDataForWidth(Int width, TBlendTileInfo *pBlend);
};

typedef char WorldHeightMapWidthOffset[(offsetof(WorldHeightMap, m_width) == 0x08) ? 1 : -1];
typedef char WorldHeightMapBorderOffset[(offsetof(WorldHeightMap, m_borderSize) == 0x10) ? 1 : -1];
typedef char WorldHeightMapDataSizeOffset[(offsetof(WorldHeightMap, m_dataSize) == 0x20) ? 1 : -1];
typedef char WorldHeightMapDataOffset[(offsetof(WorldHeightMap, m_data) == 0x24) ? 1 : -1];
typedef char WorldHeightMapFlipWidthOffset[(offsetof(WorldHeightMap, m_flipStateWidth) == 0x34) ? 1 : -1];
typedef char WorldHeightMapDrawOriginOffset[(offsetof(WorldHeightMap, m_drawOriginX) == 0x120E0) ? 1 : -1];
typedef char WorldHeightMapDrawHeightOffset[(offsetof(WorldHeightMap, m_drawHeightY) == 0x120EC) ? 1 : -1];

#endif
