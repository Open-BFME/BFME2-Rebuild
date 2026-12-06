// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA002620D4DWORDFIELD_H
#define BFME2_RVA002620D4DWORDFIELD_H

class Rva002620D4DwordField
{
public:
	int get() const;

private:
	unsigned char m_unk0x000[0x410];
	int m_value;
};

#endif
