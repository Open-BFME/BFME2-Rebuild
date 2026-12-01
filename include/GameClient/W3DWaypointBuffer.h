// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DWaypointBuffer.h: draws the waypoint paths of the selected units.
#pragma once
#ifndef BFME2_W3DWAYPOINTBUFFER_H
#define BFME2_W3DWAYPOINTBUFFER_H

#include "WW3D2/TextureBaseClass.h"

class RenderInfoClass;
class RenderObjClass;
class SegmentedLineClass;

class W3DWaypointBuffer
{
public:
	W3DWaypointBuffer();
	~W3DWaypointBuffer();

	void drawWaypoints(RenderInfoClass &rinfo);

private:
	RenderObjClass *m_waypointNodeRobj;
	SegmentedLineClass *m_line;
	TextureClass m_texture;
};

#endif
