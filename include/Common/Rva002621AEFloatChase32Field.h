// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA002621AEFLOATCHASE32FIELD_H
#define BFME2_RVA002621AEFLOATCHASE32FIELD_H

class Rva002621AEFloatChase32Field
{
public:
	float get() const;

private:
	struct Target
	{
		unsigned char m_unk0x00[0xF0];
		float m_value;
	};

	int m_unk0x00;
	Target *m_target;
};

#endif
