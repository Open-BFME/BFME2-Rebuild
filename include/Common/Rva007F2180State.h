// Rva007F2180State.h: the online stats record filled by the stats cursor,
// and the single-field accessors that operate on the same record layout.
#pragma once
#ifndef BFME2_RVA007F2180STATE_H
#define BFME2_RVA007F2180STATE_H

class Rva007F2180State
{
public:
	void reset();

private:
	__int64 m_owner;				// 0x0
	char m_pad08[0x8];				// 0x8
	char m_name[0x20];				// 0x10
	char m_key[0x20];				// 0x30
	int m_value;					// 0x50
	char m_text[0x100];				// 0x54
	int m_rank;						// 0x154
};
// SIZE 0x158

class Rva0065ECC0DwordSlot
{
public:
	void set(int value);

private:
	char m_header[0x50];			// 0x0
	int m_value;					// 0x50
};

class Rva0065ECD0LeaField
{
public:
	void *get() const;

private:
	char m_header[0x54];			// 0x0
	mutable char m_text[0x100];		// 0x54
};

class Rva0065ECE0DwordSlot
{
public:
	void set(int value);

private:
	char m_header[0x154];			// 0x0
	int m_value;					// 0x154
};

#endif
