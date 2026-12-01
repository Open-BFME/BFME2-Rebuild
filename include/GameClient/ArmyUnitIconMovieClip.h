#pragma once

#include "GameClient/ArmyMemberIconMovieClip.h"

class Image;

namespace StrategicHUD
{
// Army member icon with a row of upgrade icons that can be hovered.
class ArmyUnitIconMovieClip : public ArmyMemberIconMovieClip
{
public:
	enum { UPGRADE_ICON_COUNT = 4 };

	ArmyUnitIconMovieClip(AptMovieClipFrame *frame);
	virtual void DoUpdate();

	void OnUpgradeIconRollOver(const char *path);
	void OnUpgradeIconRollOut(const char *path);
	void SetUpgradeIconImage(int index, const Image *image);

private:
	AptCommandMapAdder m_commands;                  // +0x1C
	AptCallbackAdders m_images;                     // +0x28
	int m_value;                                    // +0x34
	bool m_flag;                                    // +0x38
	bool m_valueDirty;                              // +0x39
	bool m_flagDirty;                               // +0x3A
	const Image *m_upgradeIcons[UPGRADE_ICON_COUNT]; // +0x3C
	int m_hoveredUpgrade;                           // +0x4C
};
}
