// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA0026219APTRCHASE32FIELD_H
#define BFME2_RVA0026219APTRCHASE32FIELD_H

class Rva0026219APtrChase32Field
{
public:
	int get() const;

private:
	struct Target
	{
		unsigned char m_unk0x00[0xC0];
		int m_value;
	};

	int m_unk0x00;
	Target *m_target;
};

#endif
