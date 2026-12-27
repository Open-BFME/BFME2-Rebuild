// BFME2ScopedRenderEvent.h: names a stretch of rendering for a graphics debugger while the object is in scope.
//
// Target facts:
// - The constructor 0x00117CF0 does nothing without a name. Otherwise it copies up to 255 characters of it to +0x000,
//   appends the effect name to a fixed prefix at +0x100 (cut at 63 characters) or leaves that text empty, and calls
//   0x0011F340 with the name and the third argument.
// - The destructor 0x00117DA0 jumps to 0x0011F3C0.
// - Its callers reserve 0x140 bytes (DX8PolygonRendererClass::Render 0x00143630: 0x10C..0x24C of its frame).
#pragma once
#ifndef BFME2_BFME2SCOPEDRENDEREVENT_H
#define BFME2_BFME2SCOPEDRENDEREVENT_H

class BFME2ScopedRenderEvent
{
public:
	BFME2ScopedRenderEvent(const char *name, const char *effect, unsigned int color);	// 0x00117CF0
	~BFME2ScopedRenderEvent();								// 0x00117DA0

private:
	char m_name[0x100];		// +0x000
	char m_effect[0x40];		// +0x100
};

typedef char BFME2ScopedRenderEventSize[(sizeof(BFME2ScopedRenderEvent) == 0x140) ? 1 : -1];

#endif
