// Strategic HUD hero army details panel and its Apt-side Impl.
#pragma once

#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"
#include "GameClient/AptPlayer.h"
#include "GameClient/GameText.h"
#include "Draft/StrategicHUD/ArmyDetailsMovieClip.h"

namespace StrategicHUD
{
class ArmyDetailsPanel;

// The hero variant of the army details panel keeps its own Impl after
// the base panel state.
class HeroArmyDetailsMovieClip : public ArmyDetailsMovieClip
{
public:
	class Impl;

	virtual void notifyLeaderClicked();
	virtual void notifyLeaderRollOver();
	virtual void notifyLeaderRollOut();

	const Image *getLeaderPortrait() const;
	const Image *getLeaderTypeImage() const;
	int getLeaderRank() const;
	bool isLeaderHighlighted() const;
	bool isLeaderTypeHighlighted() const;
	bool isLeaderSelected() const;
	bool isLeaderRankProgressShown() const;

	void setLeaderPortrait(const Image *image);
	void setLeaderTypeImage(const Image *image);
	void setLeaderSelected(bool selected);
	void hideLeaderRankProgress();
	void setLeaderRank(int rank);
	void showLeaderRankProgress(float progress);

private:
	ArmyDetailsPanel *m_panel;
	Impl *m_impl;
};

class HeroArmyDetailsMovieClip::Impl
{
public:
	void OnLeaderClicked(const char *path);
	void OnLeaderRollOut(const char *path);
	void OnLeaderRollOver(const char *path);
	void OnLeaderTypeRollOut(const char *path);
	void OnLeaderTypeRollOver(const char *path);

	void SetLeaderPortrait(const Image *image);
	void SetLeaderTypeImage(const Image *image);
	void SetLeaderSelected(bool selected);
	void HideLeaderRankProgress();
	void SetLeaderQuantityString(const UnicodeString &text);
	void SetLeaderRankString(const UnicodeString &text);
	void SetLeaderRank(int rank);
	void ShowLeaderRankProgress(float progress);

	HeroArmyDetailsMovieClip *m_owner;
	unsigned int m_level;
	AsciiString m_name;
	AptCommandMapAdder m_commands;
	AptCallbackAdders m_renderImages;
	const Image *m_leaderPortrait;
	const Image *m_leaderTypeImage;
	int m_leaderRank;
	float m_rankProgress;
	bool m_leaderHighlighted;
	bool m_leaderTypeHighlighted;
	bool m_leaderSelected;
	bool m_rankProgressShown;
};

UnicodeString FormatRankString(int rank);
}

// Calls a method on a movie clip of an Apt level with one argument.
template <class T>
int CallAptMovieClipMethod(AptPlayer *player, unsigned int level, const char *clip, const char *method, const T &arg);
