#pragma once

class LivingWorldBattle;
class AptLoadMovieFrame;
class AptPlayer;
class InGameHelpBox;
class InGameHelpBoxMovieClip;
class Rva00577DE1OwningCell;
class Rva0057C04F;

namespace StrategicConflictResults
{
class Impl
{
public:
	void ExternFunc(int selector, char *result, bool setting);

private:
	unsigned char m_unrecoveredPrefix[12];
	LivingWorldBattle *m_battle;
};
}

// Invokes an ActionScript method on the movie loaded at the given Apt level.
void AptInvokeLevelMethod(AptPlayer *player, int level, const char *method, const char *argument);

namespace StrategicHUD
{
class ChecklistUIImpl;
class EndTurnButtonImpl;
class SelectionDetailsUIImpl;
class StatsDisplayImpl;
class Palantir
{
public:
	void rva005785A2(InGameHelpBox *helpBox);
};

// Owning pointer to a panel that is destroyed when its Apt movie unloads.
template <class T>
class OwnedPanel
{
public:
	T *get() const { return m_panel; }
	void clear();
	void reset(T *panel);

private:
	T *m_panel;
};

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
	void OnChecklistUnloaded(const char *path);
	void OnEndTurnButtonUnloaded(const char *path);
	void OnHelpBoxUnloaded(const char *path);
	void OnNewTurnIndicatorUnloaded(const char *path);
	void OnRadialMenuStageUnloaded(const char *path);
	void OnPalantirUnloaded(const char *path);
	void OnSelectionDetailsUnloaded(const char *path);
	void OnStatsDisplayUnloaded(const char *path);

	int m_unk00;
	int m_level;                                // Apt level shown and hidden by the HUD
	int m_state;                                // one of State
	int m_unk0C[3];
	OwnedPanel<InGameHelpBoxMovieClip> m_helpBox;
	AptLoadMovieFrame *m_loadDialogFrame;
	OwnedPanel<Rva00577DE1OwningCell> m_radialMenuStage;
	OwnedPanel<Palantir> m_palantir;
	OwnedPanel<EndTurnButtonImpl> m_endTurnButton;
	OwnedPanel<StatsDisplayImpl> m_statsDisplay;
	OwnedPanel<ChecklistUIImpl> m_checklist;
	OwnedPanel<SelectionDetailsUIImpl> m_selectionDetails;
	OwnedPanel<Rva0057C04F> m_newTurnIndicator;
};

}
