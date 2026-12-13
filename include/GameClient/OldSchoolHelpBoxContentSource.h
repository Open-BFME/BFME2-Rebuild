// OldSchoolHelpBoxContentSource.h: the abstract entry a control bar help box shows, and the plain
// help box entry that wraps a window.
#pragma once
#ifndef BFME2_OLDSCHOOLHELPBOXCONTENTSOURCE_H
#define BFME2_OLDSCHOOLHELPBOXCONTENTSOURCE_H

#include <memory>
#include "Common/GameType.h"

class ControlBar;
class GameWindow;
struct HelpBoxData;
struct TreeHintRef00217D4C;

class BfmeThingGX
{
public:
	virtual ~BfmeThingGX();
	virtual _STL::auto_ptr<BfmeThingGX> clone() = 0;
	virtual int get() = 0;
	virtual TreeHintRef00217D4C createContent() = 0;
	virtual bool bfmeEquals(const BfmeThingGX *other) const = 0;
	virtual int typeId() = 0;
};

class OldSchoolHelpBoxContentSource : public BfmeThingGX
{
public:
	virtual _STL::auto_ptr<BfmeThingGX> clone();
	virtual int get();
	virtual TreeHintRef00217D4C createContent();
	virtual bool bfmeEquals(const BfmeThingGX *other) const;
	virtual int typeId();

protected:
	ControlBar *m_owner;		// +0x04
	GameWindow *m_window;		// +0x08
	HelpBoxData *m_data;		// +0x0C
};

int bfmeSameGX(BfmeThingGX *left, BfmeThingGX *right);

#endif
