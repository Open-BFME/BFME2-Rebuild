// The primary Apt message box uses the message movie's implementation pointer.
#pragma once

#include "GameClient/AptMessageBoxMovieClip.h"

class UnicodeString;
class AptMessageBox : public AptMessageBoxMovieClip
{
public:
	AptMessageBox();
	virtual ~AptMessageBox();
	static void Show(int type, const UnicodeString &message, const UnicodeString &title);
};

typedef char AptMessageBoxSizeCheck[sizeof(AptMessageBox) == 0x08 ? 1 : -1];
