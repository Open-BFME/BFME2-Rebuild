#pragma once

#include "Rva005C847BRecord.h"

class Rva005C83C0DivAvgField
{
public:
	int get() const;

private:
	int m_unused0;
	int m_unused1;
	Rva005C847BRecord *m_begin;
	Rva005C847BRecord *m_end;
};
