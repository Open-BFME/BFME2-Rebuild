#pragma once

class AptPlayer;

// Invokes an ActionScript method on the movie loaded at the given Apt level.
void AptInvokeLevelMethod(AptPlayer *player, int level, const char *method, const char *argument);

namespace StrategicHUD
{
// The strategic HUD owns its private state through a single Impl pointer.
class HUD
{
public:
	class Impl;

	void Show();
	void FadeOut();

private:
	Impl *m_impl; // +0x00
};

class HUD::Impl
{
public:
	// Visibility of the HUD movie; fading is driven by the movie's SetState method.
	enum State
	{
		STATE_HIDDEN,
		STATE_SHOWN,
		STATE_VISIBLE,
		STATE_FADING_OUT,
		STATE_CLOSED
	};

	void OnClosed(const char *path);

	int m_unknown0; // +0x00
	int m_level;    // +0x04, Apt level of the HUD movie
	int m_state;    // +0x08
};
}
