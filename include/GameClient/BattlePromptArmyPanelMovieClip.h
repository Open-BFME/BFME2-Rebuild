#pragma once

#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

class Image;
class AptPlayer;

int CallAptMovieClipMethod(AptPlayer *player, unsigned int level, const char *clip, const char *method, const int &arg);

namespace StrategicHUD
{
// One unit slot of the army panel: the icon shown and the count beside it.
struct BattlePromptArmyPanelUnitIcon
{
	const Image *m_image;
	int m_count;
};
}

namespace _STL
{
// The army panel calls the shared resize specialization out of line.
template <> void vector<StrategicHUD::BattlePromptArmyPanelUnitIcon>::resize(size_type count, StrategicHUD::BattlePromptArmyPanelUnitIcon value);
}

namespace StrategicHUD
{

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

	void setState(int state);
	void setPortrait(const Image *image);
	void setSelected(bool selected);
	void setMouseOver(bool mouseOver);
	void setArmyName(const UnicodeString &name);
	void setUnitIconProperties(int index, const Image *image, int count);

private:
	Impl *m_impl; // +0x04
};

class BattlePromptArmyPanelMovieClip::Impl
{
public:
	void OnClicked(const char *path);
	void OnUnitIconRollOver(const char *path);
	void OnUnitIconRollOut(const char *path);

	void SetState(int state);
	void SetPortrait(const Image *image);
	void SetSelected(bool selected);
	void SetMouseOver(bool mouseOver);
	void SetArmyNameString(const UnicodeString &text);
	void SetUnitIconString(int index, const char *field, const UnicodeString &text);
	void SetUnitIconProperties(int index, const Image *image, int count);
	void SetUnitIconCount(int count);
	void SetArmyName(const UnicodeString &name);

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

// The count text of a unit icon; empty when the count is negative.
UnicodeString FormatUnitIconCount(int count);

typedef char BattlePromptArmyPanelMovieClip_Impl_size[(sizeof(BattlePromptArmyPanelMovieClip::Impl) == 0x40) ? 1 : -1];
}
