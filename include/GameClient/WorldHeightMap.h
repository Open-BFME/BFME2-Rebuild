// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// WorldHeightMap.h: terrain height grid and cell flip-state storage.
#pragma once
#ifndef BFME2_WORLDHEIGHTMAP_H
#define BFME2_WORLDHEIGHTMAP_H

#include <stddef.h>
#include <vector>
#include "Common/AsciiString.h"
#include "Common/GameType.h"
#include "Common/ICoord2D.h"
#include "GameClient/MapXYFactor.h"
#include "GameClient/TileData.h"
#include "WWLib/RefCountClass.h"

struct DataChunkInfo;
struct RGBColor;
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

// One bitmap's worth of terrain tiles; readTexClass fills these in.
struct TXTextureClass
{
	Int m_globalTextureClass;
	Int m_firstTile;
	Int m_numTiles;
	char m_unrecovered0C[0x14 - 0x0C];
	AsciiString m_name;
	char m_unrecovered18[0x28 - 0x18];
};

enum { NUM_TEXTURE_CLASSES = 0x200, NUM_SOURCE_TILES = 0x2000 };

class WorldHeightMap : public RefCountClass
{
public:
	WorldHeightMap();
	virtual ~WorldHeightMap();
	virtual bool parseBlendTileData(DataChunkInput &file, DataChunkInfo *info);
	static bool ParseWorldDictDataChunk(DataChunkInput &file, DataChunkInfo *info, void *userData);
	static Int countTiles(InputStream *stream, Bool *halfTile = 0);

	UnsignedShort getHeight(Int xIndex, Int yIndex) const;
	UnsignedShort getClippedHeight(Int x, Int y);
	void setHeight(Int xIndex, Int yIndex, UnsignedShort height);
	Bool getFlipState(Int xIndex, Int yIndex) const;
	Bool getCliffState(Int xIndex, Int yIndex) const;
	Bool setDrawOrg(Int xOrg, Int yOrg);
	void getUVForNdx(Int tileNdx, Real *minU, Real *minV, Real *maxU, Real *maxV, Bool fullTile);
	void getTerrainColorAt(Real x, Real y, RGBColor *pColor);
	AsciiString getTerrainNameAt(Real x, Real y);
	Int rva000AC4C6(Int tileNdx);

	Int getXExtent() const { return m_width; }
	Int getYExtent() const { return m_height; }
	Int getBorderSize() const { return m_borderSize; }
	Int getDataSize() const { return m_dataSize; }
	UnsignedShort *getDataPtr() const { return m_data; }

	Int m_width;
	Int m_height;
	Int m_borderSize;
	std::vector<ICoord2D> m_boundaries;
	Int m_dataSize;
	UnsignedShort *m_data;
	std::vector<UnsignedByte> m_cellFlipState;
	Int m_flipStateWidth;
	char m_unrecovered38[0x98 - 0x38];
	Short *m_tileNdxes;
	char m_unrecovered9C[0xB0 - 0x9C];
	TileData *m_sourceTiles[NUM_SOURCE_TILES];
	char m_unrecovered80B0[0x80C8 - 0x80B0];
	Int m_numTextureClasses;
	TXTextureClass m_textureClasses[NUM_TEXTURE_CLASSES];
	char m_unrecoveredD0CC[0x120D4 - 0xD0CC];
	Int m_terrainTexHeight;
	char m_unrecovered120D8[0x120E0 - 0x120D8];
	Int m_drawOriginX;
	Int m_drawOriginY;
	Int m_drawWidthX;
	Int m_drawHeightY;

	static TileData *m_alphaTiles[12];

	UnsignedByte *getRGBAlphaDataForWidth(Int width, TBlendTileInfo *pBlend);
	UnsignedByte *getPointerToTileData(Int xIndex, Int yIndex, Int width, Int lodBias, UnsignedByte *dest, Int destPitch);
};

class Gen_0074BA50
{
public:
	Bool bfmeBitA(Int xIndex, Int yIndex) const;

	char m_pad[0x08];
	Int m_width;
	Int m_height;
	char m_pad2[0x34 - 0x10];
	Int m_flipStateWidth;
	std::vector<UnsignedByte> m_cellFlipState;
};

class Gen_0074BB30
{
public:
	Bool bfmeBitA(Int xIndex, Int yIndex) const;

	char m_pad[0x08];
	Int m_width;
	Int m_height;
	char m_pad2[0x34 - 0x10];
	Int m_flipStateWidth;
	char m_pad3[0x80 - 0x38];
	std::vector<UnsignedByte> m_cellFlipState;
};

typedef char WorldHeightMapWidthOffset[(offsetof(WorldHeightMap, m_width) == 0x08) ? 1 : -1];
typedef char WorldHeightMapBorderOffset[(offsetof(WorldHeightMap, m_borderSize) == 0x10) ? 1 : -1];
typedef char WorldHeightMapDataSizeOffset[(offsetof(WorldHeightMap, m_dataSize) == 0x20) ? 1 : -1];
typedef char WorldHeightMapDataOffset[(offsetof(WorldHeightMap, m_data) == 0x24) ? 1 : -1];
typedef char WorldHeightMapTileNdxesOffset[(offsetof(WorldHeightMap, m_tileNdxes) == 0x98) ? 1 : -1];
typedef char WorldHeightMapTextureClassCountOffset[(offsetof(WorldHeightMap, m_numTextureClasses) == 0x80C8) ? 1 : -1];
typedef char WorldHeightMapTextureClassesOffset[(offsetof(WorldHeightMap, m_textureClasses) == 0x80CC) ? 1 : -1];
typedef char WorldHeightMapDrawOriginOffset[(offsetof(WorldHeightMap, m_drawOriginX) == 0x120E0) ? 1 : -1];
typedef char WorldHeightMapSourceTilesOffset[(offsetof(WorldHeightMap, m_sourceTiles) == 0xB0) ? 1 : -1];
typedef char WorldHeightMapTerrainTexHeightOffset[(offsetof(WorldHeightMap, m_terrainTexHeight) == 0x120D4) ? 1 : -1];
typedef char WorldHeightMapFlipWidthOffset[(offsetof(WorldHeightMap, m_flipStateWidth) == 0x34) ? 1 : -1];

#endif
