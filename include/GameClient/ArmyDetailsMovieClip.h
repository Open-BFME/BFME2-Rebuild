// Strategic HUD army details panel and its Apt-side Impl.
#pragma once

#include <vector>
#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"
#include "GameClient/AptScrollBar.h"

class AptPlayer;

int Rva005F2A52AptCall(AptPlayer *, int, const char *, const char *, int *, float *, float *);
int Rva00577C23AptCall(AptPlayer *, int, const char *, const char *, int *, bool *);

namespace StrategicHUD
{
// The panel owns its Impl and is told, through its first two slots after the
// destructor, when the back button or the icon list background is clicked.
// Both slots are empty in the base; the hero variant adds its own after them.
class ArmyDetailsMovieClip
{
public:
	class Impl;

	ArmyDetailsMovieClip(int level, const AsciiString &name, int iconCount, bool showCommandPoints);
	virtual ~ArmyDetailsMovieClip();
	virtual void notifyBackButtonClicked();
	virtual void notifyIconListBackgroundClicked();

private:
	Impl *m_impl;	// +0x04, owned
};

class ArmyDetailsMovieClip::Impl : public AptScrollBarListener
{
public:
	class IconSlot;

	Impl(ArmyDetailsMovieClip *owner, int level, const AsciiString &name, int iconCount, bool showCommandPoints);

	virtual void OnScrollBarPosChanged(int source, float position);

	void OnBackButtonClicked(const char *path);
	void OnBackButtonRollOver(const char *path);
	void OnBackButtonRollOut(const char *path);
	void OnIconListBackgroundClicked(const char *path);
	void SetupScrollBar();
	void HideMemberRank();
	void HideMemberRankProgress();
	void HideCommandPoints();
	void ShowMemberName(const UnicodeString &name);
	void ShowMemberRank(int rank);
	void ShowMemberRankProgress(float progress);
	void ShowCommandPoints(int points);
	void UpdateIconSlotPositions();
	void Update();
	void rva005F2E85();

private:
	ArmyDetailsMovieClip *m_owner;			// +0x04
	int m_level;							// +0x08
	AsciiString m_name;						// +0x0C
	AptCommandMapAdder m_commands;			// +0x10
	AptScrollBar *m_scrollBar;				// +0x1C, set once the scroll bar clip loads
	int m_nextIconSlotId;					// +0x20, handed out by CreateMemberIconSlot
	_STL::vector<IconSlot *> m_iconSlots;	// +0x24
	float m_iconWidth;						// +0x30, from the icon clip's dimensions
	float m_iconHeight;						// +0x34
	float m_listOffset;						// +0x38, icon list geometry used by Update and the scroll bar
	float m_listWidth;						// +0x3C
	float m_contentWidth;					// +0x40
	int m_scrollPosition;					// +0x44, last scroll bar position
	UnicodeString m_memberName;				// +0x48, text last pushed by ShowMemberName
	int m_memberRank;						// +0x4C, starts at -1
	float m_memberRankProgress;				// +0x50
	int m_commandPoints;					// +0x54, starts at -1
	unsigned char m_memberNameShown : 1;		// +0x58 bit 0: set once ShowMemberName has shown the clip
	unsigned char m_memberRankShown : 1;	// +0x58 bit 1: HideMemberRank clears it
	unsigned char m_memberRankProgressShown : 1;	// +0x58 bit 2
	unsigned char m_commandPointsShown : 1;	// +0x58 bit 3
	unsigned char m_backButtonHighlighted : 1;	// +0x58 bit 4: set on roll-over, cleared on roll-out
};

// One member icon in the list, with its Apt slot identifier and cached placement.
class ArmyDetailsMovieClip::Impl::IconSlot
{
	friend class Impl;
public:
	virtual void Dispose();
	virtual void DoMoveTo(int index);

private:
	int m_unk04[2];
	int m_slotId;
public:
	int m_index;	// +0x10, slot's position in the icon list
	float m_x;
	float m_y;
	bool m_visible;
};

typedef char ArmyDetailsMovieClip_size[(sizeof(ArmyDetailsMovieClip) == 8) ? 1 : -1];
typedef char ArmyDetailsMovieClip_Impl_size[(sizeof(ArmyDetailsMovieClip::Impl) == 0x5C) ? 1 : -1];
}
