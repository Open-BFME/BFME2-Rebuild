// The campaign region search and the pointer-vector helpers it shares; the owners are not recovered yet.
#pragma once
#ifndef BFME2_RVA003EF8E1_H
#define BFME2_RVA003EF8E1_H

class LivingWorldPlayer;

struct Rva003C4CF0Span
{
	int *m_begin;
	int *m_end;
	int *m_capacity;

	int *erase(int *where);
};

struct Rva003EF6D6Entry
{
	int m_id;
};

struct Rva003EF648Span
{
	Rva003EF6D6Entry **m_begin;
	Rva003EF6D6Entry **m_end;
};

struct Rva003EF6D6Span
{
	Rva003EF6D6Entry **m_begin;
	Rva003EF6D6Entry **m_end;
};

struct Rva003EF634Node
{
	unsigned char m_unk0x00[0x28];
	Rva003EF634Node *m_parent;
};

struct Rva003EF7DFDest
{
	struct List
	{
		void add(Rva003EF6D6Entry **entry);
	};

	unsigned char m_unk0x00[0x04];
	List m_list;
};

class Rva003EF5FBNode
{
public:
	unsigned char rva003EF5FB(int playerID);

private:
	unsigned char m_unk0x00[0x18];
	int m_playerID;			// +0x18 LivingWorldLogic::findPlayer id, -1 for none
	unsigned char m_unk0x1C[0x10];
	bool m_hasOwner;		// +0x2C
};

class Rva003EF7DF : public Rva003EF648Span
{
public:
	void rva003EF7DF(Rva003EF7DFDest *dest, int id);
};

class Rva003EF8E1
{
public:
	int Rva003EF634Count(Rva003EF634Node *node);
	bool contains(Rva003EF6D6Span *span, Rva003EF6D6Entry *entry);
	void remove(Rva003C4CF0Span *span, int value);
};

#endif
