// QuadStrip2D.h: a vector of 16-byte quads (two two-float corners each) with a
// bounds rectangle, a radius and a dirty byte, plus the placeholder views the
// ledger gives its methods.
// Target facts: the quad vector is at +0x00, the bounds rectangle at +0x0C, the
// radius at +0x1C and the dirty byte at +0x20. The translate and scale helpers
// are inline per corner; translate and scale update the bounds only when clean.
#pragma once
#ifndef BFME2_QUADSTRIP2D_H
#define BFME2_QUADSTRIP2D_H

#include <vector>
#include "Common/AreaPolygon.h"
#include "Common/Region2D.h"

class DataChunkOutput;

struct Rva00538224Offset	// a translation: two floats
{
	Real x;
	Real y;
};

struct Rva005381DCPt	// a strip corner: two floats
{
	Real x;
	Real y;

	void translate(const Rva00538224Offset &offset)
	{
		x += offset.x;
		y += offset.y;
	}

	void translate(const BfmeE8 &offset)
	{
		x += offset.x;
		y += offset.y;
	}

	void scale(Real factor)
	{
		x *= factor;
		y *= factor;
	}
};

struct Rva00538224Rect	// one quad of the strip: two corners
{
	Rva005381DCPt lo;
	Rva005381DCPt hi;
};

struct BfmePod16	// one quad of the strip: two corners
{
	Rva005381DCPt lo;
	Rva005381DCPt hi;
};

struct Rva0053821BSarAvgField	// the quad vector's raw storage pointers
{
	BfmePod16 *m_start;
	BfmePod16 *m_finish;
	BfmePod16 *m_endOfStorage;

	Int get() const;
};

struct Rva005382A6	// the quad strip's element setter
{
	_STL::vector<BfmePod16> m_quads;	// +0x00
	Rva00538224Rect m_bounds;			// +0x0C
	Real m_radius;						// +0x1C
	Bool m_boundsDirty;					// +0x20

	void rva005382B6(Int index, const BfmePod16 &quad);
};

class QuadStrip2D
{
public:
	_STL::vector<BfmePod16> m_quads;	// +0x00
	Rva00538224Rect m_bounds;			// +0x0C
	Real m_radius;						// +0x1C
	Bool m_boundsDirty;					// +0x20

	QuadStrip2D(const QuadStrip2D &other);
	QuadStrip2D &operator=(const QuadStrip2D &other);

	void rva005382F4(const BfmeE8 &offset);
	void rva00538383(Real scale);
};
typedef char QuadStrip2DSize[(sizeof(QuadStrip2D) == 0x24) ? 1 : -1];

struct Rva0053863ESub
{
	_STL::vector<BfmePod16> m_quads;	// +0x00
	Region2D m_bounds;					// +0x0C
	Real m_radius;						// +0x1C
	Bool m_boundsDirty;					// +0x20

	void rva0053856F();
	Region2D run();
	Real rva00538661();
};

struct Rva005386B7
{
	_STL::vector<BfmePod16> m_quads;	// +0x00
	Region2D m_bounds;					// +0x0C
	Real m_radius;						// +0x1C
	Bool m_boundsDirty;					// +0x20

	void rva005386B7(Rva005386B7 *other);
};

struct Rva0053850B	// the quad strip's writer
{
	_STL::vector<BfmePod16> m_quads;

	void rva0053850B(DataChunkOutput *output);
};

void Rva00538224(Rva00538224Rect *rect, const Rva00538224Offset *offset);
void Rva00538265(Rva00538224Rect *rect, Real scale);

#endif
