// W3DInGameUI: the Direct3D in-game interface (Zero Hour's W3DInGameUI.h).
// Target facts: TheGameClient's createInGameUI allocates 0xAC0 bytes and runs the constructor. The members past
// InGameUI are not recovered; only the overrides of InGameUI's pure virtuals are declared.
#pragma once
#ifndef BFME2_W3DINGAMEUI_H
#define BFME2_W3DINGAMEUI_H

#include "GameClient/InGameUI.h"

class W3DInGameUI : public InGameUI
{
public:
	W3DInGameUI();

	virtual void draw();
	virtual View *createView();
	virtual void createPalantir();

	unsigned char m_unk0x9F0[0xD0];								// +0x9F0..0xAC0
};
typedef char W3DInGameUISize[(sizeof(W3DInGameUI) == 0xAC0) ? 1 : -1];

#endif
