// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// DebugDisplay.h: the interface the debug text is drawn through (Display +0x2C).
// The first eleven slots are Zero Hour's, up to reset. BFME 2 adds slot 11: drawTerrainNormal passes it two
// points, a colour and two zeros.
#pragma once
#ifndef BFME2_DEBUGDISPLAY_H
#define BFME2_DEBUGDISPLAY_H

#include "Common/GameType.h"

class Coord3D;

class DebugDisplayInterface
{
public:
	virtual ~DebugDisplayInterface() {}

	virtual void printf(char *format, ...) = 0;
	virtual void setCursorPos(Int x, Int y) = 0;
	virtual Int getCursorXPos() = 0;
	virtual Int getCursorYPos() = 0;
	virtual Int getWidth() = 0;
	virtual Int getHeight() = 0;
	virtual void setTextColor(UnsignedInt color) = 0;
	virtual void setRightMargin(Int rightPos) = 0;
	virtual void setLeftMargin(Int leftPos) = 0;
	virtual void reset() = 0;
	virtual void drawLine(const Coord3D *start, const Coord3D *end, UnsignedInt color, Int unk1, Int unk2) = 0;
};

#endif
