// ArmySwapView.h: a living-world army-swap entry. Only its name at +0x18 is placed so far.
#pragma once
#ifndef BFME2_ARMYSWAPVIEW_H
#define BFME2_ARMYSWAPVIEW_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"

class ArmySwapView
{
public:
	Bool hasName() const;

private:
	UnsignedByte m_unk0x00[0x18];
	AsciiString m_name;	// 0x18
};

#endif
