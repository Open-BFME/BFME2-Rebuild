#pragma once

#include "GameClient/AptCallbackAdders.h"
#include "GameClient/AptLoadMovieFrame.h"

namespace StrategicHUD
{
class AbstractBattlePromptArmyPanelFactory;
class BattlePromptArmyPanel;

class AbstractBattlePromptArmyPanelFactory : public AptRefTarget
{
public:
	virtual AptRef<AbstractBattlePromptArmyPanelFactory> Clone() = 0;
	virtual TreeHintRef00217D4C CreateArmyPanelMovieClip(int level, const AsciiString &name) = 0;

	TreeHintRef00217D4C CreateArmyPanel(int level, const AsciiString &name);
};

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

	bool IsSwapButtonVisible(int index) const;
	bool IsSwapButtonEnabled(int index) const;
	void SetLayout(int layout);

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
	void SetLayout(int layout);
	void SetSwapButtonState(int index, bool enabled);
	void SwapHeroArmyPanels(int first, int second);

	struct SwapButtonState
	{
		bool m_visible;
		bool m_enabled;
	};

	enum
	{
		SWAP_BUTTON_COUNT = 2
	};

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

	BattlePromptPlayerPageMovieClip *m_owner;
	int m_level;
	AsciiString m_name;
	AptCommandMapAdder m_commands;
	int m_layout;
	PanelSlot m_garrisonPanel;
	HeroPanelSlot m_heroPanels[3];
	int m_heroPanelCount;

public:
	SwapButtonState m_swapButtons[SWAP_BUTTON_COUNT];	// +0x4C
};

typedef char BattlePromptPlayerPageMovieClip_size[(sizeof(BattlePromptPlayerPageMovieClip) == 8) ? 1 : -1];
typedef char BattlePromptPlayerPageMovieClip_Impl_size[(sizeof(BattlePromptPlayerPageMovieClip::Impl) == 0x50) ? 1 : -1];
}
