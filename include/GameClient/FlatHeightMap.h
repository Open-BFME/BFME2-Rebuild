// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// FlatHeightMap.h: tiled terrain height-map renderer deriving from BaseHeightMapRenderObjClass.
#pragma once
#ifndef BFME2_FLATHEIGHTMAP_H
#define BFME2_FLATHEIGHTMAP_H

#include <stddef.h>
#include <vector>
#include "GameClient/BaseHeightMapRenderObjClass.h"

class W3DTerrainBackground;
class RefRenderObjListIterator;

class FlatHeightMapRenderObjClass : public BaseHeightMapRenderObjClass
{
public:
	FlatHeightMapRenderObjClass(Bool useBackground);
	virtual ~FlatHeightMapRenderObjClass();

	virtual void Render(RenderInfoClass &rinfo);
	virtual void On_Frame_Update();
	virtual Int initHeightData(Int x, Int y, WorldHeightMap *pMap, RefRenderObjListIterator *pLightsIterator);
	virtual void doPartialUpdate(const IRegion2D &partialRange, WorldHeightMap *htMap, RefRenderObjListIterator *pLightsIterator);
	virtual void vslot139(Bool flag);				// slot 139: starts an update, state 1 or 2 by the flag
	virtual void vslot140(IRegion2D *region);		// slot 140: copies out the cell region the tile scan collects

	// Zero Hour declares the same four states but handles only the first three. BFME II uses the
	// fourth: states 1 and 2 move into it, and in it On_Frame_Update keeps updating tile textures,
	// two per frame, until a pass has budget left over.
	enum
	{
		STATE_IDLE,
		STATE_MOVING,
		STATE_MOVING2,
		STATE_UPDATE_TEXTURES
	};

	void *m_unk0x3884;
	W3DTerrainBackground *m_terrainBackground;
	void *m_unk0x388C;
	Int m_bgWidth;
	Int m_bgHeight;
	IRegion2D m_unk0x3898;
	Bool m_useBackground;
	UnsignedByte m_unk0x38A9[0x17];
	Bool m_updating;
	std::vector<Int> m_unk0x38C4;
	UnsignedByte m_unk0x38D0[0x60];
	Bool m_unk0x3930;
	UnsignedByte m_unk0x3931[3];
	Int m_updateState;
};

typedef char FlatHeightMapBgOffset[(offsetof(FlatHeightMapRenderObjClass, m_terrainBackground) == 0x3888) ? 1 : -1];
typedef char FlatHeightMapWidthOffset[(offsetof(FlatHeightMapRenderObjClass, m_bgWidth) == 0x3890) ? 1 : -1];
typedef char FlatHeightMapHeightOffset[(offsetof(FlatHeightMapRenderObjClass, m_bgHeight) == 0x3894) ? 1 : -1];
typedef char FlatHeightMapUpdatingOffset[(offsetof(FlatHeightMapRenderObjClass, m_updating) == 0x38C0) ? 1 : -1];
typedef char FlatHeightMapRegionOffset[(offsetof(FlatHeightMapRenderObjClass, m_unk0x3898) == 0x3898) ? 1 : -1];
typedef char FlatHeightMapFlag3930Offset[(offsetof(FlatHeightMapRenderObjClass, m_unk0x3930) == 0x3930) ? 1 : -1];
typedef char FlatHeightMapStateOffset[(offsetof(FlatHeightMapRenderObjClass, m_updateState) == 0x3934) ? 1 : -1];

#endif
