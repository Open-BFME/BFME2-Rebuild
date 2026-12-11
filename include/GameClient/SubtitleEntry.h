// SubtitleEntry.h: one timed subtitle line. SIZE 0x24.
// Target facts: constructor 0x00688550 stores the vptr, copies the text and stores the five integers and clears the
// displayed byte; the destructor is 0x006885A0 (protected, virtual). The two further virtual slots both point at the
// pure-call stub, so the class is abstract and its subtitle managers' display code reads the fields directly.
#pragma once
#ifndef BFME2_SUBTITLEENTRY_H
#define BFME2_SUBTITLEENTRY_H

#include "Common/GameType.h"
#include "Common/UnicodeString.h"

class SubTitleManager;

class SubtitleEntry
{
	friend class SubTitleManager;

public:
	SubtitleEntry(const UnicodeString &text, UnsignedInt color, Int style, Int alignment, Int line, Int startFrame, Int endFrame);	// 0x00688550

protected:
	virtual ~SubtitleEntry();	// 0x006885A0

public:
	virtual void slot1() = 0;
	virtual void slot2() = 0;

private:
	UnicodeString m_text;	// +0x04
	UnsignedInt m_color;	// +0x08
	Int m_style;			// +0x0C
	Int m_alignment;		// +0x10
	Int m_line;				// +0x14
	Int m_startFrame;		// +0x18
	Int m_endFrame;			// +0x1C
	Bool m_displayed;		// +0x20
};

#endif
