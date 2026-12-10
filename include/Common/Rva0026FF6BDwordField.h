// A field of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA0026FF6BDWORDFIELD_H
#define BFME2_RVA0026FF6BDWORDFIELD_H

class Rva0026FF6BDwordField
{
public:
	int get() const;

private:
	unsigned char m_unk0x000[0x59C];
	int m_value;
};

#endif
