// W3DGameWindowManager: the Direct3D window manager (Zero Hour's W3DGameWindowManager.h).
// Target facts: TheGameClient's createWindowManager allocates 0x40 bytes (GameWindowManager's size) and runs the
// constructor. The overrides are not declared here.
#pragma once
#ifndef BFME2_W3DGAMEWINDOWMANAGER_H
#define BFME2_W3DGAMEWINDOWMANAGER_H

#include "GameClient/GameWindowManager.h"

class W3DGameWindowManager : public GameWindowManager
{
public:
	W3DGameWindowManager();
};
typedef char W3DGameWindowManagerSize[(sizeof(W3DGameWindowManager) == 0x40) ? 1 : -1];

#endif
