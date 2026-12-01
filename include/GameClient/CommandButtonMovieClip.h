#pragma once

namespace StrategicHUD
{
// The owner table has seven slots: the destructor, four click notifications
// chosen by the Impl click handler, then roll-over and roll-out.
class CommandButtonMovieClip
{
public:
	class Impl;

	virtual ~CommandButtonMovieClip();
	virtual void notifyClickedPressed();
	virtual void notifyClickedReleased();
	virtual void notifyAltClickedPressed();
	virtual void notifyAltClickedReleased();
	virtual void notifyRollOver();
	virtual void notifyRollOut();
};

class CommandButtonMovieClip::Impl
{
public:
	void OnClicked(const char *path);
	void OnRollOver(const char *path);
	void OnRollOut(const char *path);

private:
	CommandButtonMovieClip *m_owner; // +0x00
	char m_unk0x04[0x3D];            // +0x04 through +0x40
	bool m_toggled;                  // +0x41
};
}
