#pragma once

#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "GameClient/InGameHelpBox.h"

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
	virtual void DoShow(const AptRef<InGameSimpleHelp> &help);
	virtual void DoRequestHide();
	virtual bool DoIsShown() const;
	virtual InGameSimpleHelp *DoGetContent() const;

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
	AptRef<InGameSimpleHelp> m_content; // +0x1C
};

typedef char InGameHelpBoxMovieClip_size[(sizeof(InGameHelpBoxMovieClip) == 0x20) ? 1 : -1];
