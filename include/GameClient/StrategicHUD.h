#pragma once

class AptLoadMovieFrame;
class AptPlayer;
class InGameHelpBoxMovieClip;
class Rva00577DE1OwningCell;
class Rva0057C04F;

// Invokes an ActionScript method on the movie loaded at the given Apt level.
void AptInvokeLevelMethod(AptPlayer *player, int level, const char *method, const char *argument);

namespace StrategicHUD
{
class ChecklistUIImpl;
class EndTurnButtonImpl;
class SelectionDetailsUIImpl;
class StatsDisplayImpl;

// The strategic heads-up display keeps all of its state in Impl, whose
// panels are created and destroyed as their Apt movies load and unload.
class HUD
{
public:
	class Impl;

	void Show();
	void FadeOut();
	int IsVisible() const;
	ChecklistUIImpl *GetChecklist() const;
	EndTurnButtonImpl *GetEndTurnButton() const;
	InGameHelpBoxMovieClip *GetHelpBox() const;
	AptLoadMovieFrame *GetLoadDialogFrame() const;
	Rva0057C04F *GetNewTurnIndicator() const;
	Rva00577DE1OwningCell *GetRadialMenuStage() const;
	SelectionDetailsUIImpl *GetSelectionDetails() const;
	StatsDisplayImpl *GetStatsDisplay() const;

private:
	Impl *m_impl;
};

class HUD::Impl
{
public:
	enum State
	{
		STATE_HIDDEN,
		STATE_SHOWN,
		STATE_FADING_IN,
		STATE_FADING_OUT,
		STATE_CLOSED
	};

	void OnClosed(const char *path);

	int m_unk00;
	int m_level;                                // Apt level shown and hidden by the HUD
	int m_state;                                // one of State
	int m_unk0C[3];
	InGameHelpBoxMovieClip *m_helpBox;
	AptLoadMovieFrame *m_loadDialogFrame;
	Rva00577DE1OwningCell *m_radialMenuStage;
	int m_unk24;                                // owner of the palantir panel
	EndTurnButtonImpl *m_endTurnButton;
	StatsDisplayImpl *m_statsDisplay;
	ChecklistUIImpl *m_checklist;
	SelectionDetailsUIImpl *m_selectionDetails;
	Rva0057C04F *m_newTurnIndicator;
};

}
