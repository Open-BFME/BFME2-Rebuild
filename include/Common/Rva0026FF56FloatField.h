// A field of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA0026FF56FLOATFIELD_H
#define BFME2_RVA0026FF56FLOATFIELD_H

class Rva0026FF56FloatField
{
public:
	float get() const;

private:
	unsigned char m_unk0x000[0x590];
	float m_value;
};

#endif
