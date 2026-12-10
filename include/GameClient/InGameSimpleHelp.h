#pragma once

#include "Apt/AptRef.h"

class UnicodeString;

// A reference-counted help entry shown by the in-game help box. Its table keeps
// the deleting destructor in slot 0; the constructor allocates the twenty-byte
// implementation stored at +0x08.
class InGameSimpleHelp : public AptRefTarget
{
public:
	class Impl;

	InGameSimpleHelp(const UnicodeString &title, const UnicodeString &text);
	virtual ~InGameSimpleHelp();
	int MeasureWidth(int sample);	// a shared vcall thunk dispatches to virtual slot 1

private:
	Impl *m_impl;	// +0x08
};
// SIZE 0xC
