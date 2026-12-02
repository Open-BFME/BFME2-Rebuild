#pragma once

#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD
{
class BattlePromptArmyPanelMovieClip
{
public:
	class Impl;

	virtual ~BattlePromptArmyPanelMovieClip();
	virtual void OnClicked();
	virtual void OnRollOver();
	virtual void OnRollOut();
	virtual void OnUnitIconRollOver(int index);
	virtual void OnUnitIconRollOut(int index);

private:
	Impl *m_impl;
};

class BattlePromptArmyPanelMovieClip::Impl
{
public:
	~Impl();

	void OnUnitIconRollOver(const char *path);
	void OnUnitIconRollOut(const char *path);
	void SetSelected(bool selected);
	void SetMouseOver(bool mouseOver);
	void SetArmyNameString(const UnicodeString &name);
	void SetUnitIconString(int index, const char *suffix, const UnicodeString &text);
	void SetUnitIconProperties(int index, const Image *image, int count);
	void SetUnitIconCount(int count);

private:
	struct UnitIconSlot
	{
		const Image *m_image;
		int m_count;
	};

	BattlePromptArmyPanelMovieClip *m_owner;
	int m_level;
	AsciiString m_name;
	AptCommandMapAdder m_commands;
	AptCallbackAdders m_images;
	int m_state;
	const Image *m_armyIcon;
	UnicodeString m_armyName;
	std::vector<UnitIconSlot> m_unitIcons;
	bool m_selected;
	bool m_mouseOver;
};

typedef char BattlePromptArmyPanelMovieClip_size[(sizeof(BattlePromptArmyPanelMovieClip) == 8) ? 1 : -1];
typedef char BattlePromptArmyPanelMovieClip_Impl_size[(sizeof(BattlePromptArmyPanelMovieClip::Impl) == 0x40) ? 1 : -1];
}
