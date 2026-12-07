// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA002620C7DWORDSLOT_H
#define BFME2_RVA002620C7DWORDSLOT_H

class Rva002620C7DwordSlot
{
public:
	void set(int value);

private:
	unsigned char m_unk0x000[0x410];
	int m_value;
};

#endif
