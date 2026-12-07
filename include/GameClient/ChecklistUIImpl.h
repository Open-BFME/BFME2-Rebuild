#pragma once

#include <list>
#include "Common/AsciiString.h"
#include "GameClient/AptCallbackAdders.h"
#include "GameClient/AptScrollBar.h"

class ChecklistItemRef;
struct ChecklistIteratorView;

namespace StrategicHUD
{
class ChecklistUIItemView;

// A phase paired with the game-text label of its title.
struct PhaseTitleEntry
{
	int phase;
	const char *label;
};

// The checklist panel as the HUD sees it: item creation, fading and the
// open/close list. Its own table is seven pure-call slots, which the
// implementation's destructor restores on the way out.
class ChecklistUI
{
public:
	virtual ChecklistItemRef DoCreateNewItem() = 0;
	virtual bool IsShown() const = 0;
	virtual void fadeOut() = 0;
	virtual void fadeIn() = 0;
	virtual ChecklistUIItemView *GetCurrentItem() = 0;
	virtual void RequestOpen() = 0;
	virtual void ScrollToTop() = 0;

protected:
	~ChecklistUI() {}
};

// The turn, phase and time-remaining readouts at the top of the checklist,
// also seven pure-call slots in its own table.
class ChecklistStatusUI
{
public:
	virtual int GetTurnNumber() const = 0;
	virtual void DoSetTurnNumber(int turn) = 0;
	virtual int GetCurrentPhase() const = 0;
	virtual void DoSetCurrentPhase(int phase) = 0;
	virtual bool IsTimeRemainingShown() const = 0;
	virtual void DoShowTimeRemaining(int seconds) = 0;
	virtual void DoHideTimeRemaining() = 0;

protected:
	~ChecklistStatusUI() {}
};

// The HUD allocates this as an 80-byte object when the checklist movie loads,
// passing the movie level and the checklist's clip name. Its third base
// listens to the item list's scroll bar once that movie loads.
class ChecklistUIImpl : public ChecklistUI, public ChecklistStatusUI, public AptScrollBarListener
{
public:
	class Item;
	typedef _STL::list<Item *> ItemList;

	enum State
	{
		STATE_CLOSED,
		STATE_OPENING,
		STATE_OPEN,
		STATE_CLOSING
	};

	ChecklistUIImpl(int level, const AsciiString &name);
	~ChecklistUIImpl();

	virtual ChecklistItemRef DoCreateNewItem();
	virtual bool IsShown() const;
	virtual void fadeOut();
	virtual void fadeIn();
	virtual ChecklistUIItemView *GetCurrentItem();
	virtual void RequestOpen();
	virtual void ScrollToTop();

	virtual int GetTurnNumber() const;
	virtual void DoSetTurnNumber(int turn);
	virtual int GetCurrentPhase() const;
	virtual void DoSetCurrentPhase(int phase);
	virtual bool IsTimeRemainingShown() const;
	virtual void DoShowTimeRemaining(int seconds);
	virtual void DoHideTimeRemaining();

	virtual void OnScrollBarPosChanged(int source, float position);

	void Open();
	void Close();
	void SetExpandButtonEnabled(bool enabled);
	void SetCurrentItem(ChecklistIteratorView position);
	void SortItems();
	void Update();
	float GetItemListHeight() const;

	void OnClosed(const char *path);
	void OnOpen(const char *path);
	void OnExpandButtonClicked(const char *path);
	void OnScrollBarLoaded(const char *path);
	void OnScrollBarUnloaded(const char *path);

private:
	int m_level;                   // +0x0C
	AsciiString m_name;            // +0x10
	int m_state;                   // +0x14, a State
	AptCommandMapAdder m_commands; // +0x18
	bool m_shown;                  // +0x24, starts true; fadeIn and fadeOut toggle it
	bool m_expandButtonEnabled;    // +0x25
	bool m_openPending;            // +0x26, an open requested while closing
	AptScrollBar *m_scrollBar;     // +0x28, owned; created when the scroll bar movie loads
	int m_nextItemId;              // +0x2C, numbers the clips DoCreateNewItem creates
	ItemList m_items;              // +0x30
	ItemList::iterator m_current;  // +0x34, starts at the end of the list
	bool m_sortPending;            // +0x38
	float m_viewHeight;            // +0x3C
	int m_turnNumber;              // +0x40, starts at 1
	int m_currentPhase;            // +0x44, starts at -1
	int m_timeRemaining;           // +0x48
	bool m_timeRemainingShown;     // +0x4C
};

typedef char ChecklistUIImpl_size[(sizeof(ChecklistUIImpl) == 0x50) ? 1 : -1];
}

// An item position in the checklist, passed by value to SetCurrentItem.
struct ChecklistIteratorView
{
	StrategicHUD::ChecklistUIImpl::ItemList::iterator m_position;
};
