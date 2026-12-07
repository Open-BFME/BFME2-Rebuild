#pragma once

class Rva005E3266;

// A page of the strategic region details panel, reached through its virtual table.
class RegionDetailsPage
{
public:
	virtual void slot0();
	virtual void slot1();
	virtual void slot2();
	virtual void slot3();
	virtual void slot4();
	virtual void slot5();
	virtual void slot6();
};

struct RegionDetailsPageHolder
{
	int m_unk0x00;
	int m_unk0x04;
	RegionDetailsPage *m_page;
};

class Rva005CC4DA
{
public:
	void rva005CC4DA();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC4E5
{
public:
	void rva005CC4E5();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC4F0
{
public:
	void rva005CC4F0();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC522
{
public:
	void rva005CC522();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC52D
{
public:
	void rva005CC52D();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC538
{
public:
	void rva005CC538();

	int m_unk0x00[4];
	RegionDetailsPageHolder *m_holder;
};

class Rva005CC5D3
{
public:
	void rva005CC5D3(unsigned int value);

	int m_unk0x00[3];
	unsigned int *m_target;
};

class Rva005CC5DFNamed
{
public:
	const char *name() const;
};

class Rva005CC7DCOwner
{
public:
	void rva005CC7DC();

	int m_unk0x00[2];
	Rva005E3266 *m_movieClip;
};

class Rva005E3266
{
public:
	void rva005E3266();
};
