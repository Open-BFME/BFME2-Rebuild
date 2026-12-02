// The old polygon trigger chunk record and the small helpers its parsers use. The helper
// classes keep the map's placeholder spellings.
#pragma once

#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/GameMemory.h"

// The forwarders keep the map's placeholder spellings; each passes the call on to a handler's virtual.
class OldPolygonChunkHandler
{
public:
	virtual void onFirst();
	virtual void onSecond();
};

class Rva00328CC5Forwarder
{
public:
	void rva00328CC5();

private:
	Int m_unused[6];
	OldPolygonChunkHandler *m_handler;
};

class Rva00328CCCForwarder
{
public:
	void rva00328CCC();

private:
	Int m_unused[3];
	OldPolygonChunkHandler *m_handler;
};

struct Rva003294B3Obj
{
	Int m_unused[3];
	Bool m_isWater;
};

void rva0032927A(Rva003294B3Obj *obj, Int arg);
void rva00329339(Rva003294B3Obj *obj, Int arg);

// The point list keeps the map's placeholder spellings; its buffer goes back to freeBlock.
struct Coord2D;

class Rva0030B980
{
public:
	Rva0030B980(Int capacity);
	~Rva0030B980()
	{
		if (m_begin)
			freeBlock(m_begin);
	}

protected:
	Coord2D *m_begin;
	Coord2D *m_end;
	Int m_reserved[8];
};

class Rva0030B9DD : public Rva0030B980
{
public:
	Rva0030B9DD(Int capacity);

private:
	Int m_extra;
};

// One polygon trigger record as the old map chunks store it.
class Out
{
public:
	Out();
	~Out();

	Int m_id;
	AsciiString m_name;
	AsciiString m_layerName;
	Bool m_isWater;
	Int m_unknown10;
	AsciiString m_scripts[6];
	Int m_unknown2C[7];
	Rva0030B9DD m_points;
	Bool m_isRiver;
};
