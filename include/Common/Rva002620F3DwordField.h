// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA002620F3DWORDFIELD_H
#define BFME2_RVA002620F3DWORDFIELD_H

class Rva002620F3DwordField
{
public:
	int get() const;

private:
	unsigned char m_unk0x000[0x32C];
	int m_value;
};

#endif
