// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA002620DBINTPAIRFIELD_H
#define BFME2_RVA002620DBINTPAIRFIELD_H

struct Disp32IntPair
{
	int first;
	int second;
};

class Rva002620DBIntPairField
{
public:
	void get(Disp32IntPair &out);

private:
	unsigned char m_unk0x000[0x414];
	int m_first;
	int m_second;
};

#endif
