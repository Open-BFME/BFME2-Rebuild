// A dword field of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA0051C05CDWORDFIELD_H
#define BFME2_RVA0051C05CDWORDFIELD_H

class Rva0051C05CDwordField
{
public:
	int get() const;

private:
	unsigned char m_unk0x000[0x638];
	int m_value;
};

#endif
