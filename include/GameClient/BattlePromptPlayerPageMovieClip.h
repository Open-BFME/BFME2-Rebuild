#pragma once

#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD
{
class AbstractBattlePromptArmyPanelFactory;
class BattlePromptArmyPanel;

class BattlePromptPlayerPageMovieClip
{
public:
	class Impl;
	typedef AptRef<AbstractBattlePromptArmyPanelFactory> PanelFactoryRef;

	BattlePromptPlayerPageMovieClip(int level, const AsciiString &name, int layout);
	virtual ~BattlePromptPlayerPageMovieClip();
	virtual void notifySwapButtonClicked(int index);
	virtual void notifySwapButtonRollOver(int index);
	virtual void notifySwapButtonRollOut(int index);

private:
	Impl *m_impl;
};

class BattlePromptPlayerPageMovieClip::Impl
{
public:
	Impl(BattlePromptPlayerPageMovieClip *owner, int level, const AsciiString &name, int layout);

	void OnSwapButtonClicked(const char *path);
	void OnSwapButtonRollOver(const char *path);
	void OnSwapButtonRollOut(const char *path);
	void OnArmyPanelLoaded(const char *path);

private:
	struct PanelSlot
	{
		PanelFactoryRef m_factory;
		AptRef<BattlePromptArmyPanel> m_panel;
	};

	struct HeroPanelSlot
	{
		PanelFactoryRef m_factory;
		AptRef<BattlePromptArmyPanel> m_panel;
		int m_index;
	};

	struct SwapButtonState
	{
		bool m_visible;
		bool m_enabled;
	};

	BattlePromptPlayerPageMovieClip *m_owner;
	int m_level;
	AsciiString m_name;
	AptCommandMapAdder m_commands;
	int m_layout;
	PanelSlot m_garrisonPanel;
	HeroPanelSlot m_heroPanels[3];
	int m_heroPanelCount;
	SwapButtonState m_swapButtons[2];
};

typedef char BattlePromptPlayerPageMovieClip_size[(sizeof(BattlePromptPlayerPageMovieClip) == 8) ? 1 : -1];
typedef char BattlePromptPlayerPageMovieClip_Impl_size[(sizeof(BattlePromptPlayerPageMovieClip::Impl) == 0x50) ? 1 : -1];
}
