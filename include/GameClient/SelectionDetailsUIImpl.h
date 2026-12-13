#pragma once

#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "GameClient/AptCallbackAdders.h"

class Rva005D4FFC;

namespace StrategicHUD
{
class SelectionDetailsUI;

// Told when the panel is destroyed, finishes opening and finishes closing,
// through its first, second and third slots.
class SelectionDetailsUIListener
{
public:
	virtual void OnSelectionDetailsDestroyed(SelectionDetailsUI *ui) = 0;
	virtual void OnSelectionDetailsOpened(SelectionDetailsUI *ui) = 0;
	virtual void OnSelectionDetailsClosed(SelectionDetailsUI *ui) = 0;
};

struct SelectionDetailsUINotifyCall
{
	void (SelectionDetailsUIListener::*notify)(SelectionDetailsUI *);
	SelectionDetailsUI *ui;
};

// The 16-byte listener list: apply walks the pointers while the saved index
// is latched, so a listener may unregister itself.
struct SelectionDetailsUIListenerList
{
	void apply(const SelectionDetailsUINotifyCall &call);
	void forEach(void (SelectionDetailsUIListener::*notify)(SelectionDetailsUI *), SelectionDetailsUI *ui);

	SelectionDetailsUIListener **m_items; // +0x00
	SelectionDetailsUIListener **m_end;   // +0x04
	SelectionDetailsUIListener **m_cap;   // +0x08
	unsigned int m_index;                 // +0x0C
};

// The selection details panel the HUD holds. Its own table is nine pure-call
// slots; it owns the listener list, which its destructor frees.
class SelectionDetailsUI
{
public:
	virtual bool IsPinned() const = 0;
	virtual void SetPinned(bool pinned) = 0;
	virtual int HasPanelContent() = 0;
	virtual AptRef<AptCommandMap> &SetCommand(const AptRef<AptCommandMap> &command) = 0;
	virtual void Reset() = 0;
	virtual bool IsOpen() const = 0;
	virtual bool IsClosed() const = 0;
	virtual void DoOpen() = 0;
	virtual void DoClose() = 0;

protected:
	SelectionDetailsUI();
	~SelectionDetailsUI();

	SelectionDetailsUIListenerList m_listeners; // +0x04
};

// The HUD allocates this as a 56-byte object when the selection details
// movie loads, passing the movie level and the panel's clip name.
class SelectionDetailsUIImpl : public SelectionDetailsUI
{
public:
	SelectionDetailsUIImpl(int level, const AsciiString &name);
	~SelectionDetailsUIImpl();

	virtual bool IsPinned() const;
	virtual void SetPinned(bool pinned);
	virtual int HasPanelContent();
	virtual AptRef<AptCommandMap> &SetCommand(const AptRef<AptCommandMap> &command);
	virtual void Reset();
	virtual bool IsOpen() const;
	virtual bool IsClosed() const;
	virtual void DoOpen();
	virtual void DoClose();

	void OnPanelFrameLoaded(const char *path);
	void OnPanelFrameUnloaded(const char *path);
	void Open();
	void Close();
	void SetToggleButtonEnabled(bool enabled);
	void OnToggleButtonClicked(const char *path);
	void OnClosed(const char *path);
	void OnOpened(const char *path);

private:
	enum State
	{
		STATE_CLOSED,
		STATE_OPENING,
		STATE_OPEN,
		STATE_CLOSING
	};

	int m_level;                       // +0x14
	AsciiString m_name;                // +0x18
	AptCommandMapAdder m_commands;     // +0x1C
	int m_state;                       // +0x28, a State
	bool m_pinned;                     // +0x2C
	bool m_toggleButtonEnabled;        // +0x2D
	AptRef<AptCommandMap> m_command;   // +0x30
	Rva005D4FFC *m_panel;              // +0x34, owned
};

typedef char SelectionDetailsUI_size[(sizeof(SelectionDetailsUI) == 0x14) ? 1 : -1];
typedef char SelectionDetailsUIImpl_size[(sizeof(SelectionDetailsUIImpl) == 0x38) ? 1 : -1];
}
