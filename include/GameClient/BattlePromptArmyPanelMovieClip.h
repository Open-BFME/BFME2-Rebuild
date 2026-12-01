#pragma once

#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

class Image;

namespace StrategicHUD
{
// One unit slot of the army panel: the icon shown and the count beside it.
struct BattlePromptArmyPanelUnitIcon
{
	const Image *m_image;
	int m_count;
};

class BattlePromptArmyPanelMovieClip
{
public:
	class Impl;

	virtual ~BattlePromptArmyPanelMovieClip();
	virtual void notifyClicked();
	virtual void notifyRollOut();
	virtual void notifyRollOver();
	virtual void notifyUnitIconRollOver(int index);
	virtual void notifyUnitIconRollOut(int index);

private:
	Impl *m_impl; // +0x04
};

class BattlePromptArmyPanelMovieClip::Impl
{
public:
	void OnUnitIconRollOver(const char *path);
	void OnUnitIconRollOut(const char *path);

private:
	BattlePromptArmyPanelMovieClip *m_owner;              // +0x00
	int m_level;                                          // +0x04
	AsciiString m_name;                                   // +0x08
	AptCommandMapAdder m_commands;                        // +0x0C
	AptCallbackAdders m_images;                           // +0x18
	int m_state;                                          // +0x24
	const Image *m_portrait;                              // +0x28
	UnicodeString m_armyName;                             // +0x2C
	_STL::vector<BattlePromptArmyPanelUnitIcon> m_units; // +0x30
	bool m_selected;                                      // +0x3C
	bool m_mouseOver;                                     // +0x3D
};

typedef char BattlePromptArmyPanelMovieClip_Impl_size[(sizeof(BattlePromptArmyPanelMovieClip::Impl) == 0x40) ? 1 : -1];
}
