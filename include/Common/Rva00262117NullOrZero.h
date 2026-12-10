// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA00262117NULLORZERO_H
#define BFME2_RVA00262117NULLORZERO_H

class Rva00262117NullOrZero
{
public:
	struct Entry
	{
		int m_unk0x00[2];
		int m_flag;
	};

	int get() const;

private:
	Entry *m_entry;
};

#endif
