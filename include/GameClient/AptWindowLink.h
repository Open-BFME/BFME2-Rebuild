// AptWindowLink.h: a screen's link to a window it watches.
//
// Target facts (retail game.dat; the table address is a VA): table VA 0x00C3DFA8, slot 1 0x0031455E links a target,
// slot 2 0x00314581 unlinks it. The linked window sits at +0x08.
#pragma once
#ifndef BFME2_APTWINDOWLINK_H
#define BFME2_APTWINDOWLINK_H

class GameWindow;

class AptWindowLink
{
public:
	virtual ~AptWindowLink();							// slot 0 (deleting 0x00444067), body 0x003148E6
	virtual void Link(GameWindow *target);				// slot 1, 0x0031455E
	virtual void Unlink();								// slot 2, 0x00314581

	int m_x04;											// +0x04
	GameWindow *m_target;								// +0x08: the linked window
};

#endif
