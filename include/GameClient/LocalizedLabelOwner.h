// LocalizedLabelOwner.h: an object that keeps a string-table label and resolves it
// through TheGameText on demand.
#pragma once
#ifndef BFME2_LOCALIZEDLABELOWNER_H
#define BFME2_LOCALIZEDLABELOWNER_H

#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"

class Rva003F83B5
{
public:
	UnicodeString rva003F83B5();

private:
	char m_unknown[0x18];								// +0x00
	AsciiString m_label;								// +0x18
};

#endif
