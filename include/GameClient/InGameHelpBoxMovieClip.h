#pragma once

#include "Apt/AptRef.h"
#include "Common/AsciiString.h"

class AptCommandMap;

// The HUD's help box, as the panels that fill it see it. Callers use the
// non-virtual members, which forward to the four slots; its own table is
// four pure-call slots, which the movie clip's destructor restores.
class InGameHelpBox
{
public:
	void Show(const AptRef<AptCommandMap> &content);
	void RequestHide();
	bool IsShown() const;
	AptCommandMap *GetContent() const;

protected:
	~InGameHelpBox() {}

	virtual void DoShow(const AptRef<AptCommandMap> &content) = 0;
	virtual void DoRequestHide() = 0;
	virtual bool DoIsShown() const = 0;
	virtual AptCommandMap *DoGetContent() const = 0;
};

// The HUD allocates this as a 32-byte object when the help box movie loads,
// passing the movie level and the box's clip name, and hands it to the
// Palantir and the stats panel.
class InGameHelpBoxMovieClip : public InGameHelpBox
{
public:
	InGameHelpBoxMovieClip(int level, const AsciiString &name);
	~InGameHelpBoxMovieClip();

	void Move(int position);
	void Hide();
	void Update();

protected:
	virtual void DoShow(const AptRef<AptCommandMap> &content);
	virtual void DoRequestHide();
	virtual bool DoIsShown() const;
	virtual AptCommandMap *DoGetContent() const;

private:
	enum State
	{
		STATE_NONE,
		STATE_LOADING,
		STATE_HIDDEN,
		STATE_SHOWN,
		STATE_HIDING
	};

	int m_level;                       // +0x04
	AsciiString m_name;                // +0x08
	int m_state;                       // +0x0C, a State
	int m_position;                    // +0x10, the last position passed to Move
	int m_hideDelay;                   // +0x14, frames left before a requested hide
	int m_frameCount;                  // +0x18, starts at -1
	AptRef<AptCommandMap> m_content;   // +0x1C
};

typedef char InGameHelpBoxMovieClip_size[(sizeof(InGameHelpBoxMovieClip) == 0x20) ? 1 : -1];
