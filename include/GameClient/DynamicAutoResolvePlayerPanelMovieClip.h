#pragma once

#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

class Image;
class AptPlayer;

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
	void rva005FB903(int unitCount);
	void PlayHitAnim(float damage);
	void PlayReinforceAnim(float amount);
	void ShowBanner(int index, const Image *image);
	void HideBanner(int index);
	void rva005FBBC0(const UnicodeString &playerName);

private:
	enum State
	{
		STATE_ACTIVE,
		STATE_ELIMINATED,
		STATE_SURVIVED
	};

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
	State m_state;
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
