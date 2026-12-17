// GadgetStaticTextWindow.h: the window classes behind the static text gadget.
//
// Each gadget has two GameWindow tables: a plain class and one that draws with images, which derives from it and changes only the draw and
// factory slots. The input and system slots call the gadget's own procedures. Class names follow GadgetListBoxWindow.h. The constructors
// call an intermediate GameWindow subclass that is not declared yet, so these declarations name only GameWindow as the base and must not be
// used for object size.
#pragma once
#ifndef BFME2_GADGETSTATICTEXTWINDOW_H
#define BFME2_GADGETSTATICTEXTWINDOW_H

#include "GameClient/GameWindow.h"

void W3DGadgetStaticTextDraw(GameWindow *window, WinInstanceData *instData);
void W3DGadgetStaticTextImageDraw(GameWindow *window, WinInstanceData *instData);

class GadgetStaticTextWindow : public GameWindow
{
public:
	virtual WindowMsgHandledType input(unsigned int msg, unsigned int mData1, unsigned int mData2);
	virtual WindowMsgHandledType system(unsigned int msg, unsigned int mData1, unsigned int mData2);
	virtual int draw(WinInstanceData *instData);
	virtual GameWindowFactory getWindowFactory();
	static GameWindow *__stdcall create(GameWindowCreationData *data);
};

class GadgetImageStaticTextWindow : public GadgetStaticTextWindow
{
public:
	virtual int draw(WinInstanceData *instData);
	virtual GameWindowFactory getWindowFactory();
	static GameWindow *__stdcall create(GameWindowCreationData *data);
};

#endif
