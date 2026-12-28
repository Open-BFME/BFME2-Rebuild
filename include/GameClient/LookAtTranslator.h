// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// LookAtTranslator.h: the translator that scrolls and turns the tactical camera.
// Target facts: the constructor 0x0042E926 installs the three-slot table at RVA 0x0083C938. Slot 0 is
// translateGameMessage 0x0042E9EC, slot 1 the deleting destructor 0x0042E9D0 and slot 2 0x0042E8AB, which
// returns the address of m_anchor while the right button scrolls and NULL otherwise (Zero Hour's
// getRMBScrollAnchor). Member names are Zero Hour's where translateGameMessage uses the member the same way;
// m_originalAnchor, m_isChangingFOV and m_lastPlaneID are only placed by Zero Hour's member order.
#pragma once
#ifndef BFME2_LOOKATTRANSLATOR_H
#define BFME2_LOOKATTRANSLATOR_H

#include "Common/GameMessageTranslator.h"
#include "Common/GameType.h"
#include "Common/ICoord2D.h"
#include "GameClient/View.h"

class LookAtTranslator : public GameMessageTranslator
{
public:
	virtual GameMessageDisposition translateGameMessage(const GameMessage *message);	// slot 0
	virtual const ICoord2D *getRMBScrollAnchor();										// slot 2
	Bool hasMouseMovedRecently();														// 0x0042E8C1

private:
	enum
	{
		MAX_VIEW_LOCS = 8
	};
	enum
	{
		SCROLL_NONE = 0,
		SCROLL_RMB,
		SCROLL_KEY,
		SCROLL_SCREENEDGE
	};

	void setScrolling(UnsignedInt scrollType);
	void stopScrolling();

	ICoord2D m_anchor;							// +0x04
	ICoord2D m_originalAnchor;					// +0x0C
	ICoord2D m_currentPos;						// +0x14
	Bool m_isScrollPending;						// +0x1C the right button is down; dragging past the tolerance starts the scroll
	ICoord2D m_rotateAnchor;					// +0x20 the mouse position the current rotation step starts from
	ICoord2D m_originalRotateAnchor;			// +0x28 the mouse position when the middle button went down
	ICoord2D m_rotatePos;						// +0x30 set when the middle button goes down and by each mouse position while rotating
	Bool m_isScrolling;							// +0x38
	Bool m_isRotating;							// +0x39
	Bool m_wasRotating;							// +0x3A a mouse position came in while rotating, so the scroll anchor still has to follow
	Bool m_isPitching;							// +0x3B
	Bool m_isChangingFOV;						// +0x3C
	UnsignedInt m_timestamp;					// +0x40 the frame the middle button went down
	DrawableID m_lastPlaneID;					// +0x44
	ViewLocation m_viewLocation[MAX_VIEW_LOCS];	// +0x48
	UnsignedInt m_scrollType;					// +0x148
	UnsignedInt m_scrollStartTime;				// +0x14C the time the scroll started
	UnsignedInt m_lastMouseMoveFrame;			// +0x150
	Bool m_isKeypad4Down;						// +0x154
	Bool m_isKeypad6Down;						// +0x155
	Bool m_isKeypad8Down;						// +0x156
	Bool m_isKeypad2Down;						// +0x157
};

extern LookAtTranslator *TheLookAtTranslator;

#endif
