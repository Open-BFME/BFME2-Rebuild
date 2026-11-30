#pragma once
// RadarWindowOverrideSource: what the game's radar window lookups consult before falling back to
// "ControlBar.wnd:LeftHUD" (Radar::newMap 0x002D7B6B, ControlBar::reset and update test the global too).
#include <stddef.h>
#include "Common/GameType.h"
class AptPalantir;
class GameWindow;

class RadarWindowOverrideSource
{
public:
	bool hasOverrideWindow() const;
	GameWindow *getOverrideWindow() const;
	// The script actions' forwarders (ScriptActions 0x003BD270..0x003BD459: each calls one of these through TheRadarWindowOverrideSource;
	// the map spells them on one placeholder class each). Names are roles from the callers (the control-bar buttons they flash).
	void setPlanningModeEnabled(unsigned char enable);	// 0x002D37BD (map: ?SetPlanningModeEnabled@Palantir@@QAEXE@Z)
	void flashSpellStoreButton(Int seconds);	// 0x002D381D
	void flashObjectivesButton(Int seconds);	// 0x002D382E
	void flashPlanningModeButton(Int seconds);	// 0x002D383F
	void flashHeroSelectButton(Int slot, Int frames);	// 0x002D36AE
	void flashSelectBuilderButton(Int frames);	// 0x002D36C3 (the map types its parameter void *)
	bool isClosed() const;
	Real *getRadarViewBoxCorner(Int corner);

private:
	unsigned char m_unrecovered[16];
	AptPalantir *m_palantir;

	friend struct RadarWindowOverrideLayout;
};

struct RadarWindowOverrideLayout
{
	typedef char Palantir[offsetof(RadarWindowOverrideSource, m_palantir) == 0x10 ? 1 : -1];
};

extern RadarWindowOverrideSource *theRadarWindowOverrideSource;
