// Field accessors of owners not yet recovered; the pads stand in for the owners.
#pragma once
#ifndef BFME2_RVA002C8EDDFIELDS_H
#define BFME2_RVA002C8EDDFIELDS_H

struct ChasedBlock
{
	unsigned char m_unk0x000[0x82];
	unsigned char m_byte82;
	unsigned char m_unk0x083[0x16C - 0x83];
	unsigned char m_byte16C;
};

class Rva002C8EDDDwordField
{
public:
	int get() const;

private:
	unsigned char m_unk0x000[0xB4];
	int m_value;
};

class Rva002C8EE4DwordField
{
public:
	int get() const;

private:
	unsigned char m_unk0x000[0x108];
	int m_value;
};

class Rva002C8EEBByteField
{
public:
	unsigned char get() const;

private:
	unsigned char m_unk0x000[0x130];
	unsigned char m_value;
};

class Rva002C8EF2ByteField
{
public:
	unsigned char get() const;

private:
	unsigned char m_unk0x000[0x135];
	unsigned char m_value;
};

class Rva002C8EF9ByteFloatField
{
public:
	float get() const;

private:
	unsigned char m_unk0x000[0x168];
	unsigned char m_value;
};

class Rva002C8F0CByteField
{
public:
	unsigned char get() const;

private:
	unsigned char m_unk0x000[0x16C];
	unsigned char m_value;
};

class Rva002C8F1AByteChase32Field
{
public:
	unsigned char get() const;

private:
	unsigned char m_unk0x000[4];
	ChasedBlock *m_block;
};

class Rva002C8F24ByteChase32Field
{
public:
	unsigned char get() const;

private:
	unsigned char m_unk0x000[4];
	ChasedBlock *m_block;
};

#endif
