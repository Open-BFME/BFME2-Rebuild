#pragma once

#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

class Image;

namespace StrategicHUD
{
class BattlePromptPlayerTabsMovieClip
{
public:
	virtual ~BattlePromptPlayerTabsMovieClip();
	void ShowPlayerName();
	void HidePlayerName();
	void DoSelectTab(int index);
	void SetTabCount(unsigned int count);

private:
	struct Tab
	{
		const Image *m_image;
		int m_color;
		UnicodeString m_playerName;
	};

	int m_level;
	AsciiString m_name;
	AptCommandMapAdder m_commands;
	AptCallbackAdders m_images;
	int m_selectedTab;
	_STL::vector<Tab> m_tabs;
	int m_playerNameHideCount;
};
}
