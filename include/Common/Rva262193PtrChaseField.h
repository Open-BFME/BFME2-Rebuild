// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA262193PTRCHASEFIELD_H
#define BFME2_RVA262193PTRCHASEFIELD_H

class Rva262193PtrChaseField
{
public:
	int get() const;

private:
	struct Target
	{
		unsigned char m_unk0x00[0x74];
		int m_value;
	};

	int m_unk0x00;
	Target *m_target;
};

#endif
