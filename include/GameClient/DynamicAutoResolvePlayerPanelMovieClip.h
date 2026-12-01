#pragma once

namespace StrategicHUD
{
class DynamicAutoResolvePlayerPanelMovieClip
{
public:
	class Impl;

	virtual void DoUpdate();
	virtual void NotifyChainHitAnim();
	virtual void NotifyHitAnimDone();
	virtual void NotifyReinforceAnimDone();
};

class DynamicAutoResolvePlayerPanelMovieClip::Impl
{
public:
	void OnChainHitAnim(const char *path);
	void OnHitAnimDone(const char *path);
	void OnReinforceAnimDone(const char *path);

private:
	DynamicAutoResolvePlayerPanelMovieClip *m_owner; // +0x00
	int m_state[0x12];                               // +0x04
	bool m_hitAnimPlaying;                           // +0x4C
	bool m_reinforceAnimPlaying;                     // +0x4D
};
}
