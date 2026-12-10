// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// visrasterizer.h: the vis system's ID-buffer rasterizer. Only the leading members up to the ID buffer's
// two-sided flag are modeled; the rest of the object is not declared here.
#pragma once
#ifndef BFME2_VISRASTERIZER_H
#define BFME2_VISRASTERIZER_H

#include "WWMath/Matrix3D.h"

class CameraClass;

class IDBufferClass
{
public:
	void Enable_Two_Sided_Rendering(bool onoff) { TwoSidedRenderingEnabled = onoff; }

private:
	unsigned int BackfaceID;
	unsigned int FrontfaceID;
	unsigned int CurID;
	int PixelCounter;
	int RenderMode;
	bool TwoSidedRenderingEnabled;
};

class VisRasterizerClass
{
public:
	void Enable_Two_Sided_Rendering(bool onoff);

private:
	Matrix3D ModelTransform;
	CameraClass *Camera;
	Matrix3D MVTransform;
	IDBufferClass IDBuffer;
};

#endif
