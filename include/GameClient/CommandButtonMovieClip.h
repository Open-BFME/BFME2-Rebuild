// Strategic HUD command button: a reference-counted Apt button clip and its Impl.
#pragma once

#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "GameClient/AptCallbackAdders.h"

class AptMovieClipFrame;
class Image;
class InGameHelpBox;
class InGameSimpleHelp;

namespace StrategicHUD
{
// The button owns its Impl. Its first four slots after the destructor are
// told about clicks: by the mouse button the Apt player reports (0 or 2)
// and by whether the button is enabled. The last two are told about roll-over.
class CommandButtonMovieClip : public AptRefTarget
{
public:
	class Impl;

	CommandButtonMovieClip(AptMovieClipFrame *frame, const AsciiString &name);
	virtual ~CommandButtonMovieClip();
	virtual void OnLeftClicked();
	virtual void OnLeftClickedWhileDisabled();
	virtual void OnRightClicked();
	virtual void OnRightClickedWhileDisabled();
	virtual void OnRollOver();
	virtual void OnRollOut();

	const Image *GetImage() const;
	bool IsEnabled() const;
	bool IsProductionCountShown() const;
	int GetProductionCount() const;
	bool IsTimerOverlayShown() const;
	float GetTimerProgress() const;

	void SetImage(const Image *image);
	void SetEnabled(bool enabled);
	void ShowProductionCount(int count);
	void HideProductionCount();
	void ShowTimerOverlay(float progress);
	void HideTimerOverlay();

private:
	Impl *m_impl;	// +0x08, owned
};

class CommandButtonMovieClipWithHelp : public CommandButtonMovieClip
{
public:
	virtual void OnRollOver();
	virtual AptRef<InGameSimpleHelp> CreateHelp() = 0;

private:
	InGameHelpBox *m_helpBox;
	AptRef<InGameSimpleHelp> m_help;
};

class CommandButtonMovieClip::Impl
{
public:
	Impl(CommandButtonMovieClip *owner, AptMovieClipFrame *frame, const AsciiString &name);
	~Impl();

	void OnClicked(const char *path);
	void OnRollOver(const char *path);
	void OnRollOut(const char *path);
	void SetImage(const Image *image);
	void SetEnabled(bool enabled);
	void ShowProductionCount(int count);
	void HideProductionCount();
	void ShowTimerOverlay(float progress);
	void HideTimerOverlay();
	void OnInitialized(int level);

	CommandButtonMovieClip *m_owner;	// +0x00
	AptMovieClipFrame *m_frame;			// +0x04, the frame the button's clip is created in
	int m_level;						// +0x08, starts at -1
	AsciiString m_name;					// +0x0C
	AptCommandMapAdder m_commands;		// +0x10
	AptTimerAdder m_timers;				// +0x1C
	AptCallbackAdders m_images;			// +0x28
	const Image *m_image;				// +0x34
	int m_productionCount;				// +0x38
	float m_timerProgress;				// +0x3C, starts at 1
	bool m_initialized;					// +0x40, set once the clip reports in
	bool m_enabled;						// +0x41, starts true
	bool m_productionCountShown;		// +0x42
	bool m_timerOverlayShown;			// +0x43
};

typedef char CommandButtonMovieClip_size[(sizeof(CommandButtonMovieClip) == 0xC) ? 1 : -1];
typedef char CommandButtonMovieClip_Impl_size[(sizeof(CommandButtonMovieClip::Impl) == 0x44) ? 1 : -1];
}
