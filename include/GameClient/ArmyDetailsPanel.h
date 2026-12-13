// Classes of the strategic map's army details panel and the small types its
// functions pass around. Most are known only by their retail entry points.
#pragma once

#include <map>

#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"

class ArmyDetailsPanelContext;

// The army details movie clip the panel drives.
class Rva005F2A32
{
public:
	void HideMemberName();
	void rva005F2A3A();
	void rva005F2A42();
	void rva005F2A4A();
	void rva005F2F5C(int commandPoints);
};

// The set of selected icon ids.
class Rva005F2278
{
public:
	bool rva005F2278(int id) const;
};

class Rva005F22D2 : public Rva005F2278
{
public:
	void rva005F2295(int id);
};

class Rva005F2406 : public Rva005F22D2
{
public:
	void rva005F2406(int id);
};

// The virtual base of an army details icon; it carries the reference count.
class Rva005F3F41Outer : public AptRefTarget
{
public:
	void addReference() { ++m_refCount; }
	void set(unsigned char selected);
};

class ArmyDetailsIcon : public virtual Rva005F3F41Outer
{
};

// Counted handle to an icon, stored in the panel's id map.
struct SBServer
{
	SBServer() : m_ptr(0) {}
	SBServer(const SBServer &other);
	SBServer &operator=(const SBServer &other);
	~SBServer();
	void Rva005E3B9E();
	void Rva005E3E8A(void *icon);

	ArmyDetailsIcon *m_ptr;
};

class ArmyDetailsPanelSource
{
public:
	virtual void slot0();
	virtual int getCommandPoints();
};

// The panel implementation. Its methods are currently split across several classes.
class Rva005E39AE
{
public:
	void rva005E39AE();
	void rva005E3AAA(int id);

	char m_unk0x00[8];
	ArmyDetailsPanelSource *m_source;
	int m_unk0x0C;
	int m_unk0x10;
	Rva005F2406 *m_selection;
	Rva005F2A32 *m_clip;
	_STL::map<int, SBServer> m_icons;
	int m_hoveredId;
	bool m_iconsCreated;
	bool m_commandPointsDirty;
};

class Rva005E4DAF : public Rva005E39AE
{
public:
	void Deselect(int id);
	void Select(int id);
};

class Rva005E4E1B : public Rva005E4DAF
{
public:
	void rva005E4E1B();
};

class Rva005E4087
{
public:
	void rva005E4087(int id);
};

class Rva005E4116
{
public:
	int rva005E4116();
};

class Rva005E4300Cmp
{
public:
	char operator()(int left, int right) const;

	ArmyDetailsPanelContext *m_context;
};

class Rva005E39D9ScalarStore
{
public:
	void rva005E39D9(int, int);

	char m_unk0x00[0x29];
	bool m_unk0x29;
};

class Rva005E39E0Named
{
public:
	const char *name() const;
};

class Rva005E3B1A
{
public:
	bool IsSelected(int id) const;

	char m_unk0x00[0x10];
	Rva005E39AE *m_impl;
};

class Rva005E3B25
{
public:
	void rva005E3B25(int id);

	char m_unk0x00[0x10];
	Rva005E39AE *m_impl;
};

class Rva005E3D8CFields
{
public:
	bool isZero() const;

	char m_unk0x00[0x14];
	int m_unk0x14;
};

struct Rva005E3ED3Word
{
	Rva005E3ED3Word(int value) : m_value(value) {}

	int m_value;
};

class Rva005AB7BA
{
public:
	struct Data
	{
		char m_unk0x00[8];
		int m_unk0x08;
	};

	Rva005E3ED3Word rva005E3ED3() const;

	char m_unk0x00[0x10];
	Data *m_data;
};

struct Rva005E3EE2Handle
{
	Rva005E3EE2Handle(Rva005E39AE *impl) : m_impl(impl) {}

	Rva005E39AE *m_impl;
};

class Rva005E3EE2
{
public:
	Rva005E3EE2Handle getHandle() const;

	char m_unk0x00[0x10];
	Rva005E39AE *m_impl;
};

class Rva005E4157
{
public:
	void rva005E4157(int id);

	char m_unk0x00[0x10];
	Rva005E4087 *m_impl;
};

class Rva005E69D0
{
public:
	int rva005E415F();

	char m_unk0x00[0x10];
	Rva005E4116 *m_impl;
};

class Rva005E4523
{
public:
	char rva005E4523(const int *id) const;

	Rva005E4300Cmp m_compare;
	int m_value;
};

class Rva005E508F
{
public:
	void rva005E508F(int id);
	void rva005E5097(int id);
	void rva005E509F();

	char m_unk0x00[0x10];
	Rva005E4E1B *m_impl;
};

// A panel entry that looks up its display text from a game text label.
class Rva005E3DE8
{
public:
	virtual void slot0();
	virtual void slot1();
	UnicodeString rva005E3E1D();

	char m_unk0x04[4];
	AsciiString m_label;
};
