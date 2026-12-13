// A field of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA26FFDBPTRCHASEFIELD_H
#define BFME2_RVA26FFDBPTRCHASEFIELD_H

class Rva26FFDBPtrChaseField
{
public:
	int get() const;

private:
	struct Target
	{
		unsigned char m_unk0x000[0x4C];
		int m_value;
	};

	unsigned char m_unk0x000[4];
	Target *m_target;
};

#endif
