#pragma once

namespace StrategicHUD
{
// The page's owner receives the swap button events for one of the two player slots.
class BattlePromptPlayerPageMovieClip
{
public:
	class Impl;

	virtual ~BattlePromptPlayerPageMovieClip();
	virtual void notifySwapClicked(int slot);
	virtual void notifySwapRollOver(int slot);
	virtual void notifySwapRollOut(int slot);
};

class BattlePromptPlayerPageMovieClip::Impl
{
public:
	void OnSwapButtonClicked(const char *path);
	void OnSwapButtonRollOver(const char *path);
	void OnSwapButtonRollOut(const char *path);

private:
	BattlePromptPlayerPageMovieClip *m_owner; // +0x00
};
}
