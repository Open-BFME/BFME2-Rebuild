#pragma once

#include "WW3D2/TextureAsset.h"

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
	RenderObjClass *m_waypointNodeRobj;		// +0x00
	SegmentedLineClass *m_line;			// +0x04
	TextureAsset m_texture;				// +0x08
};
