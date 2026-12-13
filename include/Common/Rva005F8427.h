// A sized-sequence view of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA005F8427_H
#define BFME2_RVA005F8427_H

class Rva005F8427
{
public:
	int rva005F8408() const;

private:
	struct Entry
	{
		unsigned m_first;
		unsigned m_second;
	};

	struct Sequence
	{
		Entry *m_begin;
		Entry *m_end;

		int size() const { return m_end - m_begin; }
	};

	struct Owner
	{
		unsigned char m_unk0x000[0x20];
		Sequence m_entries;
	};

	unsigned char m_unk0x000[4];
	Owner *m_owner;
};

#endif
