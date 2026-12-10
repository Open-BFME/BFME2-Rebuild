#pragma once
#include "Common/AsciiString.h"

// In-game side command bar. Impl holds the movie state machine: m_state is 0 when idle, 1 when
// loaded, 2 while fading in, 3 once faded in and 4 while fading out.

class AptInGameSideCommandBar
{
public:
	class Impl
	{
	public:
		void OnFadeInComplete(const char* movieName);
		void OnFadeOutComplete(const char* movieName);
		void OnLoaded(const char* movieName);

	private:
		char m_head[0x14];
		int m_state;
		AsciiString m_movieName;
		int m_reserved1c;
		int m_fadeFlag;
	};
};
