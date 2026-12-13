// A field of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA0026FF87DWORDFIELD_H
#define BFME2_RVA0026FF87DWORDFIELD_H

class Rva0026FF87DwordField
{
public:
	int get() const;

private:
	unsigned char m_unk0x000[0x560];
	int m_value;
};

#endif
