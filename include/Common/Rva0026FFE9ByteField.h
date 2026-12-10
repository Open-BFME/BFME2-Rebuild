// A field of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA0026FFE9BYTEFIELD_H
#define BFME2_RVA0026FFE9BYTEFIELD_H

class Rva0026FFE9ByteField
{
public:
	unsigned char get() const;

private:
	unsigned char m_unk0x000[0x7A4];
	unsigned char m_value;
};

#endif
