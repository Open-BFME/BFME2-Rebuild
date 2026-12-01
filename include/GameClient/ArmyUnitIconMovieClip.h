#pragma once

#include "GameClient/ArmyMemberIconMovieClip.h"

namespace StrategicHUD
{
// Unit icon clip: the member icon plus four upgrade icon images, one of which
// can be highlighted by the rollover callbacks.
class ArmyUnitIconMovieClip : public ArmyMemberIconMovieClip
{
public:
	void OnUpgradeIconRollOver(const char *path);
	void OnUpgradeIconRollOut(const char *path);

private:
	char m_reserved[0x18];            // +0x1C
	int m_updateTick;                 // +0x34
	bool m_unitStateSent;             // +0x38
	bool m_updateLogged;              // +0x39
	bool m_stateLogged;               // +0x3A
	const Image *m_upgradeImages[4];  // +0x3C
	int m_hoveredUpgrade;             // +0x4C
};

typedef char ArmyUnitIconMovieClip_size[(sizeof(ArmyUnitIconMovieClip) == 0x50) ? 1 : -1];
}
