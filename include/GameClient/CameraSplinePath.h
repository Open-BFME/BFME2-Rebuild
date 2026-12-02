// CameraSplinePath.h -- the sampled spline path that the scripted camera follows
// through a chain of waypoints.
//
// Several retail functions on the same object are still known only by
// ledger placeholder class names; they are views of SplineState.
#pragma once

#include <vector>

#include "Common/AsciiString.h"
#include "Common/Coord3D.h"
#include "GameLogic/Waypoint.h"

// One control point of the path, with the samples of the segment it starts.
struct Rva003A35A0Element
{
	enum { SAMPLE_COUNT = 10 };

	Rva003A35A0Element *rva00311431(const struct Rva00311431Arg *way);

	Real m_length;							// +0x00
	Real m_sampleLengths[SAMPLE_COUNT];		// +0x04
	Coord3D m_samples[SAMPLE_COUNT];		// +0x2C
	Coord3D m_position;						// +0xA4
	AsciiString m_name;						// +0xB0
	Int m_waypointID;						// +0xB4
};
// SIZE 0xB8
typedef char CameraSplineControlPointSize[(sizeof(Rva003A35A0Element) == 0xB8) ? 1 : -1];

// The waypoint a control point is built from.
struct Rva00311431Arg : public Waypoint
{
};

// The position of a control point, assigned on its own.
struct BlockRva003A1030BlockAssign : public Coord3DBase
{
};

class Rva003A1030BlockAssign : public Rva003A35A0Element
{
public:
	void set(const BlockRva003A1030BlockAssign &position);
};

struct SplineState
{
	virtual ~SplineState();

	Int m_unk0x04;
	Int m_unk0x08;
	Int m_unk0x0C;
	Real m_unk0x10;
	Real m_unk0x14;
	Real m_unk0x18;
	Real m_unk0x1C;
	Int m_unk0x20;
	Bool m_unk0x24;
	Int m_unk0x28;
	std::vector<Rva003A35A0Element> m_points;	// +0x2C
};

class Rva00311F46 : public SplineState
{
public:
	bool find(const Coord3D &position, Real radius);
};
