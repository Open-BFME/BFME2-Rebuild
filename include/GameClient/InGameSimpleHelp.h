#pragma once

#include "Apt/AptRef.h"
#include "Common/UnicodeString.h"

template <> bool StringBase<unsigned short>::isEmpty() const throw();

class UnicodeString;
class DisplayString;
class Coord2D;

// A reference-counted help entry shown by the in-game help box. Its table keeps
// the deleting destructor in slot 0; the constructor allocates the twenty-byte
// implementation stored at +0x08.
class InGameSimpleHelp : public AptRefTarget
{
public:
	class Impl
	{
	public:
		int SetWidthAndComputeHeight(int width);
		void Draw(const Coord2D &position, const Coord2D &size);

	private:
		InGameSimpleHelp *m_owner;
		UnicodeString m_title;
		UnicodeString m_text;
		DisplayString *m_titleString;
		DisplayString *m_textString;
	};

	InGameSimpleHelp(const UnicodeString &title, const UnicodeString &text);
	virtual ~InGameSimpleHelp();
	int MeasureWidth(int sample);	// a shared vcall thunk dispatches to virtual slot 1
	virtual int SetWidthAndComputeHeight(int width);
	virtual void Draw(const Coord2D &position, const Coord2D &size);

private:
	Impl *m_impl;	// +0x08
};
// SIZE 0xC
