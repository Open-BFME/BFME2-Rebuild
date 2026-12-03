#pragma once

#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

class Image;

namespace StrategicHUD
{
// The region award panel owns its Impl and is the Impl's owner: its four
// notification slots are told when the panel has closed, a player row was
// clicked, or the select or cancel button was pressed.
class RegionAwardMovieClip
{
public:
	class Impl;

	RegionAwardMovieClip(int level, const AsciiString &name);
	virtual ~RegionAwardMovieClip();
	virtual void OnClosed();
	virtual void OnPlayerClicked(int player);
	virtual void OnSelectButtonClicked();
	virtual void OnCancelButtonClicked();

	void FadeOut();
	void SetPlayerIcon(int player, const Image *image);
	void SetPlayerColor(int player, int color);
	void SetNumRegions(int player, int count);
	void SetNumUnits(int player, int count);
	void SelectPlayer(int player);
	void SetRegionName(const UnicodeString &name);
	void SetRegionBonusText(int index, const UnicodeString &text);
	void SetPlayerName(int index, const UnicodeString &text);

private:
	Impl *m_impl; // +0x04, owned
};

class RegionAwardMovieClip::Impl
{
public:
	enum
	{
		BONUS_TEXT_COUNT = 6
	};

	Impl(RegionAwardMovieClip *owner, int level, const AsciiString &name);
	~Impl();

	void OnOpen(const char *path);
	void OnClosed(const char *path);
	void OnCancelButtonClicked(const char *path);
	void OnSelectButtonClicked(const char *path);
	void OnPlayerClicked(const char *path);
	void FadeOut();
	void SetRegionNameString(const UnicodeString &text);
	void SetRegionBonusTextString(int index, const UnicodeString &text);
	void SetPlayerString(int index, const char *field, const UnicodeString &text);
	void SetPlayerIcon(int player, const Image *image);
	void SetPlayerColor(int player, int color);
	void SetNumRegions(int player, int count);
	void SetNumUnits(int player, int count);
	void SelectPlayer(int player);
	void SetRegionName(const UnicodeString &name);
	void SetRegionBonusText(int index, const UnicodeString &text);
	void SetPlayerName(int index, const UnicodeString &text);

private:
	struct PlayerEntry
	{
		UnicodeString m_name; // +0x00
		int m_color;          // +0x04
		const Image *m_icon;  // +0x08
		int m_numRegions;     // +0x0C
		int m_numUnits;       // +0x10
	};

	RegionAwardMovieClip *m_owner;                  // +0x00
	int m_level;                                    // +0x04
	AsciiString m_movieName;                        // +0x08
	AptCommandMapAdder m_commands;                  // +0x0C
	AptCallbackAdders m_images;                     // +0x18
	int m_state;                                    // +0x24, 0 closed, 1 open, 2 fading out, 3 faded out
	UnicodeString m_regionName;                     // +0x28
	UnicodeString m_bonusText[BONUS_TEXT_COUNT];    // +0x2C
	_STL::vector<PlayerEntry> m_players;            // +0x44
	int m_selectedPlayer;                           // +0x50, -1 when none
};

// Formats a non-negative count for a player row; negative counts are blank.
UnicodeString FormatCount(int count);

typedef char RegionAwardMovieClip_size[(sizeof(RegionAwardMovieClip) == 8) ? 1 : -1];
typedef char RegionAwardMovieClip_Impl_size[(sizeof(RegionAwardMovieClip::Impl) == 0x54) ? 1 : -1];
}
