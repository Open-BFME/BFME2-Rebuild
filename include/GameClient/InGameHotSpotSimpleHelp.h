#pragma once

#include "Apt/AptRef.h"
#include "Common/UnicodeString.h"
#include "GameClient/InGameSimpleHelp.h"

class InGameHelpBox;
class InGameHotSpot;

// Receives the hot spot notifications. Every slot of the base table is an empty
// handler, and the nonvirtual destructor only restores that table.
class InGameHotSpotListener
{
public:
	virtual void OnHotSpotPressed(InGameHotSpot *&) {}			// slot 0
	virtual void OnHotSpotReleased(InGameHotSpot *&) {}			// slot 1
	virtual void OnHotSpotDoubleClicked(InGameHotSpot *&) {}	// slot 2
	virtual void OnHotSpotRollOff(InGameHotSpot *&) {}			// slot 3
	virtual void OnHotSpotRollOver(InGameHotSpot *&) {}			// slot 4
	~InGameHotSpotListener();
};
// SIZE 0x4

// Shows a simple title and text help entry while the mouse is over a hot spot.
class InGameHotSpotSimpleHelp : public InGameHotSpotListener
{
public:
	InGameHotSpotSimpleHelp(InGameHelpBox *helpBox, InGameHotSpot *hotSpot, const UnicodeString &title, const UnicodeString &text);

	virtual void OnHotSpotRollOff(InGameHotSpot *&hotSpot);		// slot 3
	virtual void OnHotSpotRollOver(InGameHotSpot *&hotSpot);	// slot 4

private:
	InGameHelpBox *m_helpBox;			// +0x04
	InGameHotSpot *m_hotSpot;			// +0x08
	UnicodeString m_title;				// +0x0C
	UnicodeString m_text;				// +0x10
	AptRef<InGameSimpleHelp> m_help;	// +0x14
};
// SIZE 0x18
