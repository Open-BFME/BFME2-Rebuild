// A float read from a fixed offset of the owning object.
#pragma once
#ifndef BFME2_RVA004D92F7FLOATFIELD_H
#define BFME2_RVA004D92F7FLOATFIELD_H

class Rva004D92F7FloatField
{
public:
	float get() const;

private:
	unsigned char m_unk0x000[0x524];
	float m_value;
};

#endif
