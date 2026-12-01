// LivingWorldIconRegistry: a polymorphic owner of living-world icon/flag pairs.
// The vector of 8-byte entries sits right after the vtable pointer.
#pragma once
#ifndef BFME2_LIVINGWORLDICONREGISTRY_H
#define BFME2_LIVINGWORLDICONREGISTRY_H

#include <vector>
#include "Common/BitFlags.h"

class Rva0052B278;

class LivingWorldIconRegistry
{
public:
	struct Entry
	{
		Rva0052B278 *m_icon;
		BitFlags<11> m_flags;
	};

	virtual void beginTurn(int turn, int phase);
	bool contains(const Rva0052B278 *icon);

private:
	_STL::vector<Entry> m_entries;
};

#endif
