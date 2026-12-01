// The online shell's statistics screen.
#pragma once

#include "GameClient/AptOnline.h"

class AptOnline::Stats : public AptOnlineScreen
{
public:
	virtual void InitGadgets() {}
	virtual void Update() {}
	virtual int rva005A6582(int, int, unsigned char, int) { return 0; }
	virtual int GameWindowSystem(GameWindow *, unsigned int, unsigned int, unsigned int) { return 1; }
	virtual void slot6() {}

	void CurrentTab(const char *name);
	void Run();

	unsigned char m_gap60[0x8C - 0x60];
	int m_currentTab;							// +0x8C 0 Tournament, 1 OpenPlay, 2 Strategic
};
