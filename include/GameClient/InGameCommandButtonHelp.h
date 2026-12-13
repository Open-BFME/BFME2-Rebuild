// InGameCommandButtonHelp: the help box the in-game UI shows for a command
// button. The work is done by its Impl (0x38 bytes), which owns five display
// strings and up to two images. The classes spelled with placeholder names are
// the ledger's spellings for the holder and the vtable thunk; their original
// names are not established.
#pragma once
#include "Common/UnicodeString.h"

class DisplayString;
class Image;
class Rva0056D3FD;

struct FloatPair
{
	float x;
	float y;
};

class InGameCommandButtonHelp
{
public:
	class Impl
	{
	public:
		void ComputeIconSizes(FloatPair *iconSize, FloatPair *barSize, FloatPair *maxSize);
		int SetWidthAndComputeHeight(int width);
		void SetupDisplayStrings();

		Rva0056D3FD *m_owner;
		UnicodeString m_firstText;
		UnicodeString m_secondText;
		UnicodeString m_thirdText;
		UnicodeString m_fourthText;
		unsigned short m_hotkey;
		int m_width;
		DisplayString *m_displayStrings[5];
		const Image *m_resourceIcon;
		const Image *m_resourceBar;
	};
};
typedef char InGameCommandButtonHelpImplSizeCheck[sizeof(InGameCommandButtonHelp::Impl) == 0x38 ? 1 : -1];

// Impl as its destructor and deleting caller are spelled in the ledger.
class Rva0056C996
{
public:
	~Rva0056C996();
};

// Single-pointer holder of the Impl.
class Rva0056D3E3
{
public:
	void rva0056D3E3();

	Rva0056C996 *m_impl;
};

// The size slot of the owner's table forwards to the Impl at offset eight.
class Rva0056D2BD
{
public:
	void rva0056D2BD(int width);

	int m_unknown0[2];
	InGameCommandButtonHelp::Impl *m_impl;
};
