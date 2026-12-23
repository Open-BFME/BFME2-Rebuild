#pragma once

#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD
{
class RegionAwardMovieClip
{
public:
	class Impl;
	virtual ~RegionAwardMovieClip();
	void SetPlayerCount(int count);

private:
	Impl *m_impl;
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
	void SetPlayerCount(int count);
	void rva005ED8D1(const UnicodeString &text);

	struct PlayerEntry
	{
		UnicodeString m_name; // +0x00
		int m_color;
		const Image *m_icon;
		int m_regionCount;
		int m_unitCount;

		PlayerEntry() : m_color(0), m_icon(0), m_regionCount(-1), m_unitCount(-1) {}
	};

private:
	int m_unknown0;                               // +0x00
	int m_level;                                  // +0x04
	AsciiString m_movieName;                      // +0x08
	AptCommandMapAdder m_commands;                // +0x0C
	AptCallbackAdders m_icons;
	int m_unknown24;                              // +0x24
	UnicodeString m_unknown28;                    // +0x28
	UnicodeString m_bonusText[4];                 // +0x2C
	int m_unknown3C[2];                           // +0x3C
	_STL::vector<PlayerEntry> m_players;
	int m_selectedPlayer;                         // +0x50
};
}

namespace _STL
{
// Player storage uses the shared out-of-line resize specialization.
template <> void vector<StrategicHUD::RegionAwardMovieClip::Impl::PlayerEntry>::resize(size_type count, StrategicHUD::RegionAwardMovieClip::Impl::PlayerEntry value);
}
