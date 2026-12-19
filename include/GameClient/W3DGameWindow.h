// W3DGameWindow.h: the Direct3D side of a window: its border, its default background and its text.
//
// In Zero Hour this class is the window itself. Here the window keeps it at +4 as its GameWindowRenderer, and only the drawing part of the
// old class is left: the text renderer, the text position and colour and the two redraw flags, in Zero Hour's order. The ledger gives the
// class its name through blitBorderRect 0x00105584, which drawBorder 0x00105AF3 calls on the renderer.
// SIZE 0xD8 (W3DRenderedWindow holds one at +0x218 and is 0x2F0 bytes). The constructor 0x00104EBF and the destructor 0x00104DB0 are not
// written.
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#ifndef BFME2_W3DGAMEWINDOW_H
#define BFME2_W3DGAMEWINDOW_H

#include "GameClient/GameWindow.h"
#include "GameClient/GameWindowRenderer.h"
#include "WW3D2/Render2DSentenceClass.h"

class W3DGameWindow : public GameWindowRenderer
{
public:
	W3DGameWindow();

	virtual void drawBorder(GameWindow *window);
	virtual void draw(GameWindow *window, WinInstanceData *instData);
	virtual void positionChanged(int oldX, int oldY, int newX, int newY);
	virtual void setText(const UnicodeString *text);
	virtual void setFont(GameFont *font);
	virtual ~W3DGameWindow();

	void getTextSize(const UnicodeString *text, int *width, int *height);
	void setTextLoc(int x, int y);
	void drawText(int color);

protected:
	void blitBorderRect(int x, int y, int width, int height);

	Render2DSentenceClass m_textRenderer;	// +0x04
	ICoord2D m_textPos;						// +0xC8
	int m_currTextColor;					// +0xD0
	bool m_needPolyDraw;					// +0xD4
	bool m_newTextPos;						// +0xD5
};
typedef char W3DGameWindowSize[(sizeof(W3DGameWindow) == 0xD8) ? 1 : -1];

// The window the window manager creates when no gadget class is asked for, and the base of the gadget window classes: a GameWindow that holds
// its own renderer. SIZE 0x2F0. The name is a description; Zero Hour has no such class.
class W3DRenderedWindow : public GameWindow
{
public:
	W3DRenderedWindow(GameWindowCreationData *data);
	virtual ~W3DRenderedWindow();
	virtual int draw(WinInstanceData *instData);
	virtual GameWindowFactory getWindowFactory();
	virtual bool supportsWindowRenderer();

	static GameWindow *__stdcall create(GameWindowCreationData *data);

protected:
	W3DGameWindow m_windowRenderer;			// +0x218
};
typedef char W3DRenderedWindowSize[(sizeof(W3DRenderedWindow) == 0x2F0) ? 1 : -1];

#endif
