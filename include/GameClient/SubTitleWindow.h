// SubTitleWindow.h: the scrolling subtitle window. It queues text lines and
// shows them through one DisplayString per line.
//
// Target facts: the constructor 0x00260865 and the destructor 0x00260A3C give
// the layout; 0x002606E6 moves the front of the queue into the next line. The
// names SubTitleWindow and UpdateDraw are WorldBuilder's, SubTitleRenderState
// is in UpdateDraw's error message. Member and state names are structural.
// The ledger lists other methods of this class under the placeholders
// Rva0025FB9B (see Rva0025FB9B.h) and BfmeItemKA.
#pragma once
#ifndef BFME2_SUBTITLEWINDOW_H
#define BFME2_SUBTITLEWINDOW_H

#include <vector>
#include "Common/UnicodeString.h"

class DisplayString;
class GameFont;

enum SubTitleRenderState
{
	SUBTITLE_FADE_IN = 0,
	SUBTITLE_HIDDEN = 1,
	SUBTITLE_FADE_OUT = 2,
	SUBTITLE_VISIBLE = 3,
	SUBTITLE_INITIAL = 4
};

class SubTitleWindow
{
public:
	SubTitleWindow(GameFont *font, float left, float bottom, int width, int lineCount, int displayTime, int windowColor);	// 0x00260865
	~SubTitleWindow();						// 0x00260A3C

private:
	struct QueuedLine
	{
		UnicodeString Text;
		int Color;
	};

	bool UpdateDraw();						// 0x002602DA: false while nothing is to be drawn

	DisplayString *m_displayString;			// +0x00
	GameFont *m_font;						// +0x04
	std::vector<QueuedLine> m_queue;		// +0x08
	SubTitleRenderState m_state;			// +0x14
	int m_displayTime;						// +0x18
	int m_timeLeft;							// +0x1C: UpdateDraw takes 33 off per call while the window is visible and the queue is empty; at 0 the fade-out starts
	int m_width;							// +0x20
	int m_lineCount;						// +0x24
	int m_alpha;							// +0x28
	int m_windowColor;						// +0x2C
	int m_lineHeight;						// +0x30
	DisplayString **m_lines;				// +0x34
	int *m_lineColors;						// +0x38
	int m_nextLine;							// +0x3C
	int m_unk0x40;							// +0x40
	float m_scrollOffset;					// +0x44
	float m_scrollStep;						// +0x48
	float m_windowRect[4];					// +0x4C: left, top, right, bottom
	float m_textRect[4];					// +0x5C: the window inset by half a line on each side
};

typedef char SubTitleWindowSize[(sizeof(SubTitleWindow) == 0x6C) ? 1 : -1];

#endif
