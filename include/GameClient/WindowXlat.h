// WindowXlat.h: the message translator that feeds raw mouse and key messages to the window system.
// Target facts (retail game.dat): translateGameMessage is slot 0 of its table (0x0040FF12, priority 10 in
// GameClient::init). BFME 2 adds a mode word at +0x04: the translator copies it into the window manager's
// +0x3C before each message and only runs the shell and input checks for the modes that need them.
#pragma once
#ifndef BFME2_WINDOWXLAT_H
#define BFME2_WINDOWXLAT_H

#include "Common/GameType.h"
#include "Common/GameMessageTranslator.h"

enum GameWindowMessage;

// 0x0040FE7A: maps a raw mouse message to the window system's message.
GameWindowMessage rawMouseToWindowMessage(const GameMessage *msg);

class WindowTranslator : public GameMessageTranslator
{
public:
	virtual GameMessageDisposition translateGameMessage(const GameMessage *msg);	// slot 0, 0x0040FF12

	Int m_mode;										// +0x04
};

#endif
