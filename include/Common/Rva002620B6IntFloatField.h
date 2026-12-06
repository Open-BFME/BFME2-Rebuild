// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA002620B6INTFLOATFIELD_H
#define BFME2_RVA002620B6INTFLOATFIELD_H

class Rva002620B6IntFloatField
{
public:
	void set(int value);

private:
	unsigned char m_unk0x000[0x1AC];
	float m_value;
};

#endif
