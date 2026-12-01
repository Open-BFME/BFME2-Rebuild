#pragma once

// The button's owner receives the clip's mouse callbacks.
class InGameCommandButtonMovieClipListener
{
public:
	virtual ~InGameCommandButtonMovieClipListener();
	virtual void unused1();
	virtual void onMouseOver();
	virtual void onLeftClickAlternate();
	virtual void onLeftClick();
	virtual void onRightClickAlternate();
	virtual void onRightClick();
};

class InGameCommandButtonMovieClip
{
public:
	class Impl;
};

class InGameCommandButtonMovieClip::Impl
{
public:
	enum { STATE_ALTERNATE_CLICK = 6 };

	void OnInitialized(const char *);
	void OnPress(const char *);
	void OnOverButton(const char *);

	InGameCommandButtonMovieClipListener *m_listener;
	char m_pad04[0x4C - 0x04];
	bool m_initialized;
	char m_pad4D[0x50 - 0x4D];
	int m_state;
};
