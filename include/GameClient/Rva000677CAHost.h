// Rva000677CAHost.h: terrain render object view of the cell visibility bit grid rebuilt by updateView.
#pragma once
#ifndef BFME2_RVA000677CAHOST_H
#define BFME2_RVA000677CAHOST_H

#include <vector>
#include "Common/GameType.h"
#include "GameClient/WorldHeightMap.h"

struct Rva000677CAHost
{
	Bool rva000677CA(Int x, Int y, Real height);
	void updateView(Bool full, Int minX, Int maxX, Int minY, Int maxY);

	UnsignedByte m_unk0x0[0x37A0];
	Real m_viewHeight;
	UnsignedByte m_unk0x37A4[0x1C];
	WorldHeightMap *m_map;
	UnsignedByte m_unk0x37C4[0x3C];
	std::vector<bool> m_view;
};

#endif
