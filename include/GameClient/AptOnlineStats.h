// The online shell's persistent statistics screen. Only what the rows written so far use is declared.
//
// Target facts (retail game.dat): the shell pointer sits at +0x58 and the statistics table at +0x60; the table keeps the
// selected tab (tournament, open play, strategic) right after its AptStats base, at +0x2C.
#pragma once

#include "GameClient/AptOnline.h"
#include "GameClient/AptOnlineShell.h"
#include "GameClient/AptStats.h"

// A node of the byte-keyed statistics maps (STLport red-black tree layout).
struct AptStatNode
{
	Int m_color;
	AptStatNode *m_parent;
	AptStatNode *m_left;
	AptStatNode *m_right;
	unsigned char m_key;
};

// A byte-keyed statistics map: the tree header node, whose parent is the root.
class Rva005B8053
{
public:
	void *rva005B8053(const unsigned char *key);

private:
	AptStatNode *m_header;
};

// The table operation the ledger keeps outside the GameStats classes.
class Rva005DE96B : public AptStats
{
public:
	void rva005DE96B();
};

class AptOnlineStatsTable : public Rva005DE96B
{
public:
	virtual Rva00559AC1 *statsSlot1();
	virtual int statsSlot2(int side);

	Int m_tab;
};

class Rva005B8EBB
{
public:
	void Run();
	void rva005B89A1();
	void rva005B8A40();
	void rva005B8D1C();

protected:
	unsigned char m_pad00[0x58];
	AptOnlineShell *m_shell;
	Int m_unknown5C;
	AptOnlineStatsTable m_table;
};

class AptOnline::Stats : public Rva005B8EBB
{
public:
	void CurrentTab(const char *tab);
};

class Rva00517EA2
{
public:
	void rva00517EA2();
};

class Rva005B800A
{
public:
	void rva005B800A();

private:
	unsigned char m_pad00[0x58];
	Rva00517EA2 *m_shell;
};

class Rva005B8012
{
public:
	Int rva005B8012(Int, Int, Int, Int);
};
