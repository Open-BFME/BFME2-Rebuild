#pragma once

#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD
{
class DynamicAutoResolvePlayerPanelMovieClip
{
public:
	class Impl;

	virtual ~DynamicAutoResolvePlayerPanelMovieClip();
	virtual void OnChainHitAnim() = 0;
	virtual void OnHitAnimDone() = 0;
	virtual void OnReinforceAnimDone() = 0;

private:
	Impl *m_impl;
};

class DynamicAutoResolvePlayerPanelMovieClip::Impl
{
public:
	void ShowEliminated();
	void ShowSurvived();
	void SetPlayerNameString(const UnicodeString &name);
	void SetPlayerUnitCountString(const UnicodeString &count);
	void SetPlayerHealth(float health);
	void PlayHitAnim(float amount);
	void PlayReinforceAnim(float amount);
	void ShowBanner(int index, const Image *image);
	void HideBanner(int index);

private:
	struct BannerSlot
	{
		const Image *m_image;
		bool m_visible;
	};

	DynamicAutoResolvePlayerPanelMovieClip *m_owner;
	int m_level;
	AsciiString m_name;
	AptCommandMapAdder m_commands;
	AptCallbackAdders m_images;
	int m_state;
	UnicodeString m_playerName;
	int m_playerColor;
	const Image *m_playerIcon;
	float m_playerHealth;
	int m_unitCount;
	BannerSlot m_banners[2];
	bool m_playingHitAnim;
	bool m_playingReinforceAnim;
};

typedef char DynamicAutoResolvePlayerPanelMovieClip_size[(sizeof(DynamicAutoResolvePlayerPanelMovieClip) == 8) ? 1 : -1];
typedef char DynamicAutoResolvePlayerPanelMovieClip_Impl_size[(sizeof(DynamicAutoResolvePlayerPanelMovieClip::Impl) == 0x50) ? 1 : -1];
}
