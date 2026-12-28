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

struct Coord3D;
struct DataChunkInfo;
struct RGBColor;
class DataChunkInput;

struct TargaHeader
{
	UnsignedByte idLength;
	UnsignedByte colorMapType;
	UnsignedByte imageType;
	UnsignedByte colorMapSpecification[5];
	Short xOrigin;
	Short yOrigin;
	Short width;
	Short height;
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
	Int m_width;
	char m_unrecovered10[0x14 - 0x10];
	AsciiString m_name;
	ICoord2D m_positionInTexture;
	char m_unrecovered20[0x28 - 0x20];
};

struct TCliffInfo
{
	TCliffInfo() : u0(0.0f), v0(0.0f), u1(0.0f), v1(0.0f), u2(0.0f), v2(0.0f), u3(0.0f), v3(0.0f), flip(false), mutant(false), tileIndex(0) {}
	Real u0, v0;
	Real u1, v1;
	Real u2, v2;
	Real u3, v3;
	Bool flip;
	Bool mutant;
	Short tileIndex;
};

enum { NUM_TEXTURE_CLASSES = 0x200, NUM_SOURCE_TILES = 0x1000 };

class WorldHeightMap : public RefCountClass
{
public:
	WorldHeightMap();
	virtual ~WorldHeightMap();
	virtual bool parseBlendTileData(DataChunkInput &file, DataChunkInfo *info);
	static bool ParseEnvironmentDataChunk(DataChunkInput &file, DataChunkInfo *info, void *userData);
	static bool ParseWorldDictDataChunk(DataChunkInput &file, DataChunkInfo *info, void *userData);
	static Int countTiles(InputStream *stream, Bool *halfTile = 0);
	static Bool readTiles(InputStream *pStr, InputStream *pNormalStr, TileData **tiles, Int numRows);

	UnsignedShort getHeight(Int xIndex, Int yIndex) const;
	UnsignedShort getClippedHeight(Int x, Int y)
	{
		if (x < 0)
			x = 0;
		else if (x >= m_width)
			x = m_width - 1;

		if (y < 0)
			y = 0;
		else if (y >= m_height)
			y = m_height - 1;

		return m_data[x + y * m_width];
	}
	void setHeight(Int xIndex, Int yIndex, UnsignedShort height);
	Bool getFlipState(Int xIndex, Int yIndex) const;
	void setFlipState(Int xIndex, Int yIndex, Bool value);
	Bool getTessellationState(Int xIndex, Int yIndex) const;
	void setTessellationState(Int xIndex, Int yIndex, Bool value);
	void clearTessellationState();
	void setVisibilityState(Int xIndex, Int yIndex, UnsignedByte value);
	void clearVisibilityState();
	void setVisibilityCircle(const Coord3D *center, Real radius, UnsignedByte value);
	void setPassableState(Int xIndex, Int yIndex, UnsignedByte value);
	void setImpassableToPlayersState(Int xIndex, Int yIndex, Bool state);
	UnsignedByte getImpassableToPlayersState(Int xIndex, Int yIndex);
	void setPassageWidthState(Int xIndex, Int yIndex, UnsignedByte value);
	void setExtraPassableState(Int xIndex, Int yIndex, Bool state);
	void setTerrainClassState(Int xIndex, Int yIndex, UnsignedByte value);
	Byte getTerrainClassState(Int xIndex, Int yIndex);
	Bool getCliffState(Int xIndex, Int yIndex) const;
	void setCliffState(Int xIndex, Int yIndex, Bool state);
	Bool isCliffMappedTexture(Int xIndex, Int yIndex);
	Bool shouldFlipForCliff(Int xIndex, Int yIndex);
	Bool setDrawOrg(Int xOrg, Int yOrg);
	Int updateTileTexturePositions(Int *edgeHeight);
	void getUVForNdx(Int tileNdx, Real *minU, Real *minV, Real *maxU, Real *maxV, Bool fullTile);
	Bool getUVForTileIndex(Int ndx, Short tileNdx, Real U[4], Real V[4], Bool fullTile);
	Bool getUVData(Int xIndex, Int yIndex, Real U[4], Real V[4], Bool fullTile);
	Bool getExtraAlphaUVData(Int xIndex, Int yIndex, Real U[4], Real V[4], UnsignedByte alpha[4], Bool *needFlip, Bool *cliff);
	void getAlphaUVData(Int xIndex, Int yIndex, UnsignedByte alpha[4], Int unused);
	void getTerrainColorAt(Real x, Real y, RGBColor *pColor);
	AsciiString getTerrainNameAt(Real x, Real y);
	Int rva000AC4C6(Int tileNdx);
	Int rva000ADC93(Int xIndex, Int yIndex, Bool baseClass);
	Bool rva000AE37E(Int xIndex, Int yIndex);
	void rva000AE44B(Int xIndex, Int yIndex, TCliffInfo *info);
	void walk();
	void setCellCliffFlagFromHeights(Int xIndex, Int yIndex);

	Int getXExtent() const { return m_width; }
	Int getYExtent() const { return m_height; }
	Int getBorderSize() const { return m_borderSize; }
	Int getDrawOrgX() const { return m_drawOriginX; }
	Int getDrawOrgY() const { return m_drawOriginY; }
	Int getDrawWidth() const { return m_drawWidthX; }
	Int getDrawHeight() const { return m_drawHeightY; }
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
	std::vector<UnsignedByte> m_cellCliffState;
	std::vector<UnsignedByte> m_cellTessellationState;
	std::vector<UnsignedByte> m_cellVisibilityState;
	std::vector<UnsignedByte> m_cellPassableState;
	std::vector<UnsignedByte> m_cellImpassableToPlayersState;
	std::vector<UnsignedByte> m_cellPassageWidthState;
	std::vector<UnsignedByte> m_cellExtraPassableState;
	std::vector<UnsignedByte> m_cellTerrainClassState;
	Short *m_tileNdxes;
	Int *m_blendTileNdxes;
	Int *m_cliffInfoNdxes;
	Int *m_extraBlendTileNdxes;
	Int m_numBitmapTiles;
	Int m_numEdgeTiles;
	TileData *m_sourceTiles[NUM_SOURCE_TILES];
	TileData *m_edgeTiles[NUM_SOURCE_TILES];
	std::vector<TBlendTileInfo> m_blendedTiles;
	std::vector<TCliffInfo> m_cliffInfo;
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

	TileData *getSourceTile(UnsignedInt ndx);
	Bool getRawTileData(Short tileNdx, Int width, UnsignedByte *buffer, Int bufLen, Int channel);
	void blendTile(TBlendTileInfo *pBlend, Int width, Int channel);
	UnsignedByte *getRGBAlphaDataForWidth(Int width, TBlendTileInfo *pBlend);
	UnsignedByte *getPointerToTileData(Int xIndex, Int yIndex, Int width, Int lodBias, UnsignedByte *dest, Int destPitch);

protected:
	void readTexClass(TXTextureClass *texClass, TileData **tileData);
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
