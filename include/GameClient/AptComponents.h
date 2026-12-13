#pragma once
#include "Common/AsciiString.h"

class GameWindow;
struct ComponentHashTable;

// One entry of the registered Apt component table, keyed by name.
struct ComponentHashNode
{
	ComponentHashNode *m_next;
	AsciiString m_name;
	int m_unk08[4];
	GameWindow *m_window;
	int m_unk1C[4];
	bool m_visible;
};

// Forward iterator over the component hash table buckets.
class Rva000411084
{
public:
	void *advance();
	void *next();

	ComponentHashNode *m_cur;
	ComponentHashTable *m_table;
};

struct ComponentHashTable
{
	Rva000411084 begin();
	ComponentHashNode *find(const AsciiString *name) throw();
};

extern ComponentHashTable TheAptComponentTable;

class AptView3D;
class AptElement;

// One entry of the registered 3D view table, keyed by name.
struct AptViewNode
{
	AptViewNode *m_next;
	AsciiString m_name;
	AptView3D *m_view;
};

struct AptViewTable
{
	AptViewNode *find(const AsciiString *name) throw();
};

extern AptViewTable TheAptViewTable;

// One entry of the global Apt element table, keyed by name.
struct AptElementNode
{
	AptElementNode *m_next;
	AsciiString m_name;
	AptElement *m_element;
};

struct AptElementTable
{
	AptElementNode *find(const AsciiString *name) throw();
};

extern AptElementTable TheAptElementTable;

// Runs the callback of every registered component window.
class Rva004114EF
{
public:
	static void rva004114EF();
};

// Clears the visible flag of every registered component.
class Rva00411523
{
public:
	static void rva00411523();
};
