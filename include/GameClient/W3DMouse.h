// W3DMouse: the Direct3D cursor over Win32Mouse (Zero Hour's W3DMouse.h).
// Target facts: TheGameClient's createMouse allocates 0x60A8 bytes and runs the constructor. The members past
// Win32Mouse are not recovered.
#pragma once
#ifndef BFME2_W3DMOUSE_H
#define BFME2_W3DMOUSE_H

#include "GameClient/Win32Mouse.h"
#include "WW3D2/SurfaceClass.h"
#include "GameClient/W3DSnowManager.h"

class CameraClass;

// The ledger spells the D3D texture helpers' cursor parameter with this file-scope enum, not Mouse::MouseCursor.
enum MouseCursor
{
};

class W3DMouse : public Win32Mouse
{
public:
	enum { MAX_2D_CURSOR_ANIM_FRAMES = 21 };

	W3DMouse();
	virtual ~W3DMouse();
	virtual void init();
	virtual void reset();
	virtual void draw();
	virtual void setCursor(MouseCursor cursor);
	virtual void setRedrawMode(RedrawMode mode);

private:
	void initD3DAssets();
	void initPolygonAssets();
	void freeD3DAssets();
	void freePolygonAssets();
	void freeW3DAssets();
	void initW3DAssets();
	void setCursorDirection(MouseCursor cursor);
	bool releaseD3DCursorTextures(::MouseCursor cursor);
	bool loadD3DCursorTextures(::MouseCursor cursor);

	// One texture handle per cursor and animation frame, shared by every W3DMouse.
	static BfmeResetTextureRef cursorTextures[NUM_MOUSE_CURSORS][MAX_2D_CURSOR_ANIM_FRAMES];

public:
	MouseCursor m_currentD3DCursor;									// +0x6024
	SurfaceClass m_currentD3DSurface[MAX_2D_CURSOR_ANIM_FRAMES];	// +0x6028
	ICoord2D m_currentHotSpot;										// +0x607C
	int m_currentFrames;											// +0x6084
	float m_currentAnimFrame;										// +0x6088
	int m_currentD3DFrame;											// +0x608C
	int m_lastAnimTime;												// +0x6090
	float m_currentFMS;												// +0x6094
	bool m_drawing;													// +0x6098
	CameraClass *m_camera;											// +0x609C
	MouseCursor m_currentW3DCursor;									// +0x60A0
	MouseCursor m_currentPolygonCursor;								// +0x60A4
};
typedef char W3DMouseSize[(sizeof(W3DMouse) == 0x60A8) ? 1 : -1];

#endif
