#pragma once

#include "GameClient/ArmyMemberIconMovieClip.h"

namespace StrategicHUD
{
class ArmyUnitIconMovieClip : public ArmyMemberIconMovieClip
{
public:
	ArmyUnitIconMovieClip(AptMovieClipFrame *frame);
	virtual void DoUpdate();

	void OnUpgradeIconRollOver(const char *path);
	void OnUpgradeIconRollOut(const char *path);
	void SetRank(int rank);
	void SetUpgradeOverlayShown(bool shown);
	void SetUpgradeIconImage(int index, const Image *image);

private:
	AptCommandMapAdder m_commands;
	AptCallbackAdders m_images;
	int m_rank;
	bool m_upgradeOverlayShown;
	bool m_rankClean;
	bool m_upgradeOverlayClean;
	const Image *m_upgradeImages[4];
	int m_rollOverUpgradeIndex;
};

typedef char ArmyUnitIconMovieClip_size[(sizeof(ArmyUnitIconMovieClip) == 0x50) ? 1 : -1];
}
