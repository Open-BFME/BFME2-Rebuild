// W3DMouse: the Direct3D cursor over Win32Mouse (Zero Hour's W3DMouse.h).
// Target facts: TheGameClient's createMouse allocates 0x60A8 bytes and runs the constructor. The members past
// Win32Mouse are not recovered.
#pragma once
#ifndef BFME2_W3DMOUSE_H
#define BFME2_W3DMOUSE_H

#include "GameClient/Win32Mouse.h"

class W3DMouse : public Win32Mouse
{
public:
	W3DMouse();
	virtual void init();

private:
	void freePolygonAssets();

public:
	unsigned char m_unk0x6024[0x84];								// +0x6024..0x60A8
};
typedef char W3DMouseSize[(sizeof(W3DMouse) == 0x60A8) ? 1 : -1];

#endif
