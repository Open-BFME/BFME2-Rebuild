#pragma once
#ifndef BFME2_LIVINGWORLDTUTORIALTASK_H
#define BFME2_LIVINGWORLDTUTORIALTASK_H

#include "Common/GameType.h"

// The tutorial task conditions below keep the map's placeholder spellings until their real classes are recovered.
struct Rva0056A9DE
{
	char m_pad[0x8];
	Bool m_firstDone;
	Bool m_secondDone;

	void rva0056A9DE(Int unused);
};

struct TutorialTaskConditionPrefix
{
	char m_pad[0x14];
};

// The second condition is a base of the task, so its callback reaches the owning task through the base offset.
struct Rva0056A9B5 : public TutorialTaskConditionPrefix, public Rva0056A9DE
{
	Bool m_complete;

	void rva0056A9B5();
	void rva0056A9C6();
};

struct Rva0056A9EDScalarStore
{
	char m_pad[0x9];
	Bool m_done;

	void rva0056A9ED(Int unused);
};

struct Rva0056A9F4Arg
{
	char m_pad[0x2C];
	Int m_id;
};

struct Rva0056A9F4
{
	char m_pad[0x4];
	Int m_player;
	Int m_id;
	Bool m_done;

	void rva0056A9F4(Int player, const Rva0056A9F4Arg *arg);
};

struct Rva0056AA10Word
{
	char m_pad[0x1C];
	Int m_value;
};

struct Rva0056AA10
{
	char m_pad[0x10];
	Int m_value;

	Int rva0056AA10(Rva0056AA10Word *word);
};

struct Rva0056AA22
{
	char m_pad[0x4];
	Int m_player;
	Int m_unused;
	Bool m_done;

	void rva0056AA22(Int player, Int unused);
};

struct Rva0056AAA6
{
	char m_pad[0x4];
	Int m_second;
	Int m_first;
	Bool m_done;

	void rva0056AAA6(Int first, Int second);
};

struct Rva00318FA1MainOwner
{
	Int rva00318FA1();
};

struct Rva0056AAF4
{
	char m_pad[0x18];
	Rva00318FA1MainOwner *m_owner;
	Int m_expected;

	Int rva0056AAF4();
};

struct Rva0056AB09
{
	char m_pad[0x10];
	Int m_first;
	Int m_second;

	Int matchesPair(Int first, Int second) const;
};

struct TutorialTaskByteTarget
{
	char m_pad[0x26];
	UnsignedByte m_value;
};

struct Rva0056AD79ByteChaseField
{
	char m_pad[0xC];
	TutorialTaskByteTarget *m_target;

	UnsignedByte get() const;
};

struct Rva0056B119ZeroSetter
{
	char m_pad[0x1C];
	Bool m_enabled;

	void disable();
};

#endif
