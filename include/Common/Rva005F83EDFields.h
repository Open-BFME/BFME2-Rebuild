// A fields accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA005F83EDFIELDS_H
#define BFME2_RVA005F83EDFIELDS_H

class Rva005F83EDFields
{
public:
	unsigned get() const;

private:
	struct Owner
	{
		unsigned char m_unk0x000[0xC];
		unsigned m_fields[3];
	};

	unsigned char m_unk0x000[4];
	Owner *m_owner;
};

#endif
