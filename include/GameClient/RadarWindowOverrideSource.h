#pragma once
// RadarWindowOverrideSource: what the game's radar window lookups consult before falling back to
// "ControlBar.wnd:LeftHUD" (Radar::newMap 0x002D7B6B, ControlBar::reset and update test the global too).
// The accessors read the flags and input window from the owned AptPalantir.
#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"
class AptPalantir;
class GameWindow;

class RadarWindowOverrideSource : public SubsystemInterface, public Snapshot
{
public:
	bool hasOverrideWindow() const;
	bool isSidebarClosed() const;	// 0x002D35E6: the closed bit OnClosed sets on the owned sidebar
	GameWindow *getOverrideWindow() const;
	void setScrollHidden(Bool hidden);	// 0x002D3615: the script actions at 0x003BB7E2/0x003BB7F0 clear and set it
	// The script actions' forwarders (ScriptActions 0x003BD270..0x003BD459: each calls one of these through TheRadarWindowOverrideSource;
	// the map spells them on one placeholder class each). Names are roles from the callers (the control-bar buttons they flash).
	void setPlanningModeEnabled(unsigned char enable);	// 0x002D37BD (map: ?SetPlanningModeEnabled@Palantir@@QAEXE@Z)
	void flashSpellStoreButton(Int frames);	// 0x002D381D
	void flashObjectivesButton(Int frames);	// 0x002D382E
	void flashPlanningModeButton(Int frames);	// 0x002D383F
	void flashHeroSelectButton(Int slot, Int frames);	// 0x002D36AE
	void flashSelectBuilderButton(Int frames);	// 0x002D36C3 (the map types its parameter void *)
	Real *getRadarViewBoxCorner(Int corner);
	Bool isScrollShown() const;	// 0x002D3627: outside the living world, the sidebar's scroll flag (the map names it LivingWorld::check)
private:
	AptPalantir *m_palantir;	// +0x10
};

extern RadarWindowOverrideSource *theRadarWindowOverrideSource;
