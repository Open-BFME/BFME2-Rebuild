// StrategicVeterancy.h: the strategic map's veterancy window, which lists the
// units of a finished battle with their level and kill counts in an Apt movie.
#pragma once
#ifndef BFME2_STRATEGICVETERANCY_H
#define BFME2_STRATEGICVETERANCY_H

#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

class Image;
class Rva005FA854Inner;

// One listed unit.
struct BfmeStringRecord005EC43C
{
	UnicodeString m_name;
	int m_level;
	int m_battles;
	int m_killsInBattle;
	int m_killsInWar;
	const Image *m_image;
};

// The element and range spellings under which retail destroys the unit records.
struct Rva005EC594 : public BfmeStringRecord005EC43C
{
};

void Rva005EC594Clear(Rva005EC594 *first, Rva005EC594 *last);

class Rva005EC9F9
{
public:
	void rva005EC9F9();

private:
	Rva005EC594 *m_start;
	Rva005EC594 *m_finish;
};

class Rva005EC156DivAvgField
{
public:
	int get() const;

private:
	BfmeStringRecord005EC43C *m_unitsStart;
	BfmeStringRecord005EC43C *m_unitsFinish;
	BfmeStringRecord005EC43C *m_unitsEndOfStorage;
};

class Rva005EC17EDivAvgField
{
public:
	int get() const;

private:
	int m_unk0x00;
	BfmeStringRecord005EC43C *m_unitsStart;
	BfmeStringRecord005EC43C *m_unitsFinish;
	BfmeStringRecord005EC43C *m_unitsEndOfStorage;
};

class Rva005FA854
{
public:
	bool rva005FA854();

private:
	Rva005FA854Inner *m_inner;
};

class StrategicVeterancy
{
public:
	class Data;
	class Impl;

	bool Show();
	void Hide();
	void FadeOut();

protected:
	Impl *m_impl;
};

void Rva005EC135Delete(StrategicVeterancy::Data **slot);

// The units the window lists; the Apt image bindings follow them.
class StrategicVeterancy::Data
{
public:
	virtual ~Data();

	void rva005EC296();

private:
	BfmeStringRecord005EC43C *m_unitsStart;
	BfmeStringRecord005EC43C *m_unitsFinish;
	BfmeStringRecord005EC43C *m_unitsEndOfStorage;
	AptCallbackAdders m_images;
};

class StrategicVeterancy::Impl
{
public:
	void ExternFunc(int query, char *value, bool set);

	StrategicVeterancy *m_owner;
	int m_level;				// the Apt movie level that shows the window
	int m_state;
	int m_unitCount;
	Rva005FA854 m_fade;
	AptCommandMapAdder m_commands;
	AptExternHandlerAdder m_externHandlers;
};

// The window implementation under the name its destructor is known by.
class Rva005EC09B
{
public:
	~Rva005EC09B();
};

class Rva005EC422
{
public:
	~Rva005EC422();
	void clear();

private:
	Rva005EC09B *m_impl;
};

class Rva005EC288 : public StrategicVeterancy
{
public:
	bool rva005EC288() const;
};

#endif
