#pragma once

#include "Common/UnicodeString.h"

// One element of the player list at the end of the region award Impl; the
// constructor values come from the one-argument resize.
struct Rva005EE06CRecord
{
	Rva005EE06CRecord() : m_unk04(0), m_unk08(0), m_unk0C(-1), m_unk10(-1) {}

	UnicodeString m_unk00;
	int m_unk04;
	int m_unk08;
	int m_unk0C;
	int m_unk10;
};

class Rva005EE06CVector
{
public:
	void resize(unsigned int count, Rva005EE06CRecord value);
	void resize(unsigned int count);
};
