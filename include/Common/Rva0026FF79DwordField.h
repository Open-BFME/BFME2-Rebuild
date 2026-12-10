// A field of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA0026FF79DWORDFIELD_H
#define BFME2_RVA0026FF79DWORDFIELD_H

class Rva0026FF79DwordField
{
public:
	int get() const;

private:
	unsigned char m_unk0x000[0x5A4];
	int m_value;
};

#endif
