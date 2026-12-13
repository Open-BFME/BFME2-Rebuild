#pragma once

#include "Common/AsciiString.h"

class Image;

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
	void SetAutoAbilityOverlayVisibility(bool visible);
	void SetFlashEffectVisibility(bool visible);
	void SetProductionCount(int count);
	void SetState(int state);
	void SetImage(const Image *image);

	InGameCommandButtonMovieClipListener *m_listener;
	char m_pad04[0x08 - 0x04];
	int m_level;
	AsciiString m_name;
	char m_pad10[0x4C - 0x10];
	bool m_initialized;
	char m_pad4D[0x50 - 0x4D];
	int m_state;
	bool m_autoAbilityOverlayVisible;
	bool m_flashEffectVisible;
	char m_pad56[0x58 - 0x56];
	int m_productionCount;
	const Image *m_image;
};
