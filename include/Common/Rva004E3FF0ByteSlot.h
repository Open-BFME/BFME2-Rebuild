// A byte slot of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA004E3FF0BYTESLOT_H
#define BFME2_RVA004E3FF0BYTESLOT_H

class Rva004E3FF0ByteSlot
{
public:
	void set(unsigned char value);

private:
	unsigned char m_unk0x000[0x0A];
	unsigned char m_value;
};

#endif
