// The primary Apt message box uses the message movie's implementation pointer.
#pragma once

#include "GameClient/AptMessageBoxMovieClip.h"

class UnicodeString;

class AptMessageBox : public AptMessageBoxMovieClip
{
public:
	AptMessageBox();
	virtual ~AptMessageBox();

	static bool isShown();	// 0x00437EDC
	static void Change(int kind, const UnicodeString &title, const UnicodeString &text);	// retitles the open box
};

typedef char AptMessageBoxSizeCheck[sizeof(AptMessageBox) == 0x08 ? 1 : -1];
