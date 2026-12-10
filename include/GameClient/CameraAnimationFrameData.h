// CameraAnimationFrameData.h: per-channel keyframe interpolation for camera animations.
#pragma once
#ifndef BFME2_CAMERAANIMATIONFRAMEDATA_H
#define BFME2_CAMERAANIMATIONFRAMEDATA_H

#include "Common/GameType.h"

class DataChunkInput;
class DataChunkOutput;
struct DataChunkInfo;

// Pairs an interpolation type with the four-character tag stored in map data.
struct InterpolationTag
{
	Int interpolation;
	UnsignedInt tag;
};

class CameraAnimationFrameData
{
public:
	enum InterpolationType
	{
		INTERPOLATE_NONE,
		INTERPOLATE_LINEAR,
		INTERPOLATE_SPLINE
	};

	Real doInterpolate(Real t, Real *prev, Int prevFrame, Real *start, Int startFrame,
		Real *end, Int endFrame, Real *next, Int nextFrame);

	InterpolationType m_interpolation;
};

class Rva005C702D
{
public:
	bool rva005C702D(DataChunkInput *file, DataChunkInfo *info);

	Int m_interpolation;
};

class Rva005C706A
{
public:
	void rva005C706A(DataChunkOutput *file);

	Int m_interpolation;
};

class Rva005C743B
{
public:
	bool rva005C743B() const;

	Int m_current;
	Int m_count;
};

#endif
