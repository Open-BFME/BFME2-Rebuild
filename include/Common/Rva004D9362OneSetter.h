// A setter that raises a one-byte flag.
#pragma once
#ifndef BFME2_RVA004D9362ONESETTER_H
#define BFME2_RVA004D9362ONESETTER_H

class Rva004D9362OneSetter
{
public:
	void enable();

private:
	unsigned char m_unk0x000[0x20];
	unsigned char m_flag;
};

#endif
