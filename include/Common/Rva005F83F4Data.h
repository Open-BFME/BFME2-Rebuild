// A three-component record of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA005F83F4DATA_H
#define BFME2_RVA005F83F4DATA_H

struct Rva005F83F4Data
{
	float m_x;
	float m_y;
	float m_z;
};

class Rva005F83F4
{
public:
	void rva005F83F4(const Rva005F83F4Data &data);

private:
	struct Owner
	{
		unsigned char m_unk0x000[0xC];
		Rva005F83F4Data m_data;
	};

	unsigned char m_unk0x000[4];
	Owner *m_owner;
};

#endif
