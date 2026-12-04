#pragma once

#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD
{
class RegionAwardMovieClip
{
public:
	class Impl;
};

class RegionAwardMovieClip::Impl
{
public:
	void SetRegionNameString(const UnicodeString &text);
	void SetRegionBonusTextString(int index, const UnicodeString &text);
	void SetPlayerString(int index, const char *field, const UnicodeString &text);
	void SetRegionBonusText(int index, const UnicodeString &text);
	void SetPlayerName(int index, const UnicodeString &text);
	void SelectPlayer(int index);

private:
	struct PlayerEntry
	{
		UnicodeString m_name; // +0x00
		char m_rest[16];
	};

	int m_unknown0;                               // +0x00
	int m_level;                                  // +0x04
	AsciiString m_movieName;                      // +0x08
	AptCommandMapAdder m_commands;                // +0x0C
	AptExternHandlerAdder m_externalHandlers;     // +0x18
	int m_unknown24[2];                           // +0x24
	UnicodeString m_bonusText[4];                 // +0x2C
	int m_unknown3C[2];                           // +0x3C
	PlayerEntry *m_players;                       // +0x44
	int m_unknown48[2];                           // +0x48
	int m_selectedPlayer;                         // +0x50
};
}
