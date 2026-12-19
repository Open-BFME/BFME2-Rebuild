// GadgetPushButtonWindow.h: the window classes behind the push button gadget.
//
// Each gadget has two GameWindow tables: a plain class and one that draws with images, which derives from it and changes only the draw and
// factory slots. The input and system slots call the gadget's own procedures. Class names follow GadgetListBoxWindow.h. The constructors
// call an intermediate GameWindow subclass that is not declared yet, so these declarations name only GameWindow as the base and must not be
// used for object size.
#pragma once
#ifndef BFME2_GADGETPUSHBUTTONWINDOW_H
#define BFME2_GADGETPUSHBUTTONWINDOW_H

#include "GameClient/GameWindow.h"

void W3DGadgetPushButtonDraw(GameWindow *window, WinInstanceData *instData);
void W3DGadgetPushButtonImageDraw(GameWindow *window, WinInstanceData *instData);

class GadgetPushButtonWindow : public GameWindow
{
public:
	virtual WindowMsgHandledType input(unsigned int msg, unsigned int mData1, unsigned int mData2);
	virtual WindowMsgHandledType system(unsigned int msg, unsigned int mData1, unsigned int mData2);
	virtual int draw(WinInstanceData *instData);
	virtual int invokeCallback();
	virtual bool isPushButton() const;
	virtual GameWindowFactory getWindowFactory();
	static GameWindow *__stdcall create(GameWindowCreationData *data);
};

class GadgetImagePushButtonWindow : public GadgetPushButtonWindow
{
public:
	virtual int draw(WinInstanceData *instData);
	virtual GameWindowFactory getWindowFactory();
	static GameWindow *__stdcall create(GameWindowCreationData *data);
};

// The buttons of the command bar: the image button with its own click sounds.
class GadgetCommandButtonWindow : public GadgetImagePushButtonWindow
{
public:
	virtual WindowMsgHandledType input(unsigned int msg, unsigned int mData1, unsigned int mData2);
	virtual GameWindowFactory getWindowFactory();
	static GameWindow *__stdcall create(GameWindowCreationData *data);
};

#endif
