// Rva0025FB9B.h: the fade state record reset beside GameSubTitle. Only the
// fields its reset touches are named: the state at +0x14 (1 and 4 also clear
// the count at +0x28, every state but 3 returns to 0) and the time pair at
// +0x18/+0x1C (the first is copied into the second).
#pragma once
#ifndef BFME2_RVA0025FB9B_H
#define BFME2_RVA0025FB9B_H

class Rva0025FB9B
{
public:
	void rva0025FB9B();

private:
	int m_unknown00[5];
	int m_state;
	int m_nextTime;
	int m_lastTime;
	int m_unknown20[2];
	int m_count;
};

#endif
