// Strategic HUD build queue details: the panel and its Impl.
#pragma once

#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD
{
// The panel owns its Impl.
class BuildQueueDetailsMovieClip
{
public:
	class Impl
	{
	public:
		class InProgressIconSlot;
		class QueuedIconSlot;

		enum
		{
			QUEUED_SLOT_COUNT = 7
		};

		void ShowUnitName(const UnicodeString &name);
		void HideUnitName();
		void ShowBuildTime(int seconds);
		void HideBuildTime();
		void ShowCommandPoints(int points);
		void HideCommandPoints();
		void OnBackButtonRollOver(void *);
		void OnBackButtonRollOut(void *);

		BuildQueueDetailsMovieClip *m_owner;				// +0x00
		int m_level;										// +0x04
		AsciiString m_name;									// +0x08
		UnicodeString m_title;								// +0x0C
		int m_queueIndex;									// +0x10, the constructor's last argument
		AptCommandMapAdder m_commands;						// +0x14
		AptCallbackAdders m_images;							// +0x20
		AptCustomRenderAdder m_renders;						// +0x2C
		InProgressIconSlot *m_inProgressSlot;				// +0x38
		QueuedIconSlot *m_queuedSlots[QUEUED_SLOT_COUNT];	// +0x3C
		UnicodeString m_unitName;							// +0x58
		int m_buildTime;									// +0x5C, -1 until shown
		int m_commandPoints;								// +0x60, -1 until shown
		bool m_unitNameShown;								// +0x64
		bool m_buildTimeShown;								// +0x65
		bool m_commandPointsShown;							// +0x66
		bool m_backButtonRolledOver;						// +0x67, set by the back button's roll-over handlers
	};

	virtual ~BuildQueueDetailsMovieClip();

	void ShowUnitName(const UnicodeString &name);
	void HideUnitName();
	void HideBuildTime();
	void HideCommandPoints();

private:
	Impl *m_impl;	// +0x04, owned
};

// The slot showing the unit being built.
class BuildQueueDetailsMovieClip::Impl::InProgressIconSlot
{
public:
	virtual void DoSetState(int state);

	void SetQuantityString(int quantity);

private:
	unsigned char m_unk0x04[0x18];
	Impl *m_owner;	// +0x1C
};

// One queued unit's icon; the slot's text setters build the Apt path from the owning Impl.
class BuildQueueDetailsMovieClip::Impl::QueuedIconSlot
{
public:
	virtual void DoSetState(int state);

	void SetNumTurnsString(int turns);

private:
	unsigned char m_unk0x04[0x18];
	Impl *m_owner;	// +0x1C
	int m_index;	// +0x20
};

UnicodeString Rva005F6B74Format(int quantity);

// The remaining-turns text: the singular line for one turn, else the formatted plural line.
UnicodeString FormatNumTurnsString(int turns);

typedef char BuildQueueDetailsMovieClip_size[(sizeof(BuildQueueDetailsMovieClip) == 8) ? 1 : -1];
typedef char BuildQueueDetailsMovieClip_Impl_size[(sizeof(BuildQueueDetailsMovieClip::Impl) == 0x68) ? 1 : -1];
}
