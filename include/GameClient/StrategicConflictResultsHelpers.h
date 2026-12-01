#pragma once
#ifndef BFME2_STRATEGICCONFLICTRESULTSHELPERS_H
#define BFME2_STRATEGICCONFLICTRESULTSHELPERS_H

// Packs a (side, index) pair into one key and splits it back apart. The class
// name is unproven, so the row's address-derived spelling is kept.
class Rva005EB7CD
{
public:
	enum { PAIR_SCALE = 10000 };

	int packPair(int side, int index);
	int rva005EB7DE(int key);
	int rva005EB7ED(int key);
};

// Holds a pointer to a record whose third field is a state code; states 0
// and 4 are idle. The class name is unproven.
class Rva005EB87A
{
public:
	struct State
	{
		int m_unk0;
		int m_unk4;
		int m_state;
	};

	bool rva005EB87A();

private:
	State *m_state;
};

#endif
