#pragma once

#include "Common/AsciiString.h"
#include "GameClient/AptCallbackAdders.h"

// Interface for the strategic HUD clips that animate a turn change.
class TurnAnimation
{
public:
	virtual bool isPlaying() const = 0;
	virtual void DoPlay(int turn) = 0;
};

// Plays the turn-number clip of an Apt level and waits for its "_OnDone" command.
class TurnNumberAnimation : public TurnAnimation
{
public:
	virtual bool isPlaying() const { return m_playing; }
	virtual void DoPlay(int turn);

	void OnDone(const char *path);

private:
	unsigned int m_level;
	AsciiString m_clipName;
	AptCommandMapAdder m_commands;
	bool m_playing;
};

typedef char TurnNumberAnimation_size[(sizeof(TurnNumberAnimation) == 0x1C) ? 1 : -1];
