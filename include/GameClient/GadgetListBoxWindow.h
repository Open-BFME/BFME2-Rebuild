// GadgetListBoxWindow.h: the window classes behind the list box gadgets.
//
// Retail has four GameWindow tables of eleven slots for these. All four share the system slot, which calls
// GadgetListBoxSystem. The input slot calls GadgetListBoxInput in the first and third classes and
// GadgetListBoxMultiInput in the other two. The draw slot is the plain list box draw in the first two and the image
// draw in the last two. The factory slot returns each class's own window factory. The constructors show that the
// second and third classes derive from the first and the fourth from the third. Class names are inferred from those
// callees. The first constructor calls an intermediate GameWindow subclass that is not declared yet, so these
// declarations name only GameWindow as the base and must not be used for object size.
#pragma once
#ifndef BFME2_GADGETLISTBOXWINDOW_H
#define BFME2_GADGETLISTBOXWINDOW_H

#include "GameClient/GameWindow.h"

void W3DGadgetListBoxDraw(GameWindow *window, WinInstanceData *instData);
void W3DGadgetListBoxImageDraw(GameWindow *window, WinInstanceData *instData);

class GadgetListBoxWindow : public GameWindow
{
public:
	virtual WindowMsgHandledType input(unsigned int msg, unsigned int mData1, unsigned int mData2);
	virtual WindowMsgHandledType system(unsigned int msg, unsigned int mData1, unsigned int mData2);
	virtual int draw(WinInstanceData *instData);
	virtual GameWindowFactory getWindowFactory();
	static GameWindow *__stdcall create(GameWindowCreationData *data);
};

class GadgetMultiListBoxWindow : public GadgetListBoxWindow
{
public:
	virtual WindowMsgHandledType input(unsigned int msg, unsigned int mData1, unsigned int mData2);
	virtual GameWindowFactory getWindowFactory();
	static GameWindow *__stdcall create(GameWindowCreationData *data);
};

class GadgetImageListBoxWindow : public GadgetListBoxWindow
{
public:
	virtual int draw(WinInstanceData *instData);
	virtual GameWindowFactory getWindowFactory();
	static GameWindow *__stdcall create(GameWindowCreationData *data);
};

class GadgetImageMultiListBoxWindow : public GadgetImageListBoxWindow
{
public:
	virtual WindowMsgHandledType input(unsigned int msg, unsigned int mData1, unsigned int mData2);
	virtual GameWindowFactory getWindowFactory();
	static GameWindow *__stdcall create(GameWindowCreationData *data);
};

#endif
