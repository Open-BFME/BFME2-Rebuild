// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA002621A4BYTECHASE32FIELD_H
#define BFME2_RVA002621A4BYTECHASE32FIELD_H

class Rva002621A4ByteChase32Field
{
public:
	unsigned char get() const;

private:
	struct Target
	{
		unsigned char m_unk0x00[0xD0];
		unsigned char m_value;
	};

	int m_unk0x00;
	Target *m_target;
};

#endif
