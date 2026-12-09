// Credits.h: the scrolling credits roll the main menu starts (constructor 0x005B776E, SIZE 0x48).
#pragma once
#ifndef BFME2_CREDITS_H
#define BFME2_CREDITS_H

class Credits
{
public:
	Credits();										// 0x005B776E
	virtual Credits *destroy(unsigned int flags);	// slot 0: the scalar deleting destructor (flags 0 destroys without freeing)
	virtual void start();							// slot 1
	virtual void load();							// slot 2

private:
	unsigned char m_state[0x44];
};
typedef char CreditsSizeCheck[sizeof(Credits)==0x48 ? 1 : -1];

extern Credits *g_Va00E06474;						// 0x00E06474: the live credits roll, if any

#endif
