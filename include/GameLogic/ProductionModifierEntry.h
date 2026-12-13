// ProductionModifierEntry.h: one ProductionModifier block of a production module's data (a name, the
// objects it applies to and two scale values).
// Layout from the constructor and destructor: the name at +0, the object filter at +4, two Reals at +8
// and +0xC and two flags at +0x10 and +0x11.
#pragma once
#ifndef BFME2_PRODUCTIONMODIFIERENTRY_H
#define BFME2_PRODUCTIONMODIFIERENTRY_H

#include "Common/AsciiString.h"
#include "Common/GameType.h"
#include "GameLogic/ObjectFilter.h"

class ProductionModifierEntry
{
public:
	ProductionModifierEntry();
	~ProductionModifierEntry();

	AsciiString m_name;			// +0x00
	ObjectFilter m_filter;		// +0x04
	Real m_unk0x08;				// +0x08
	Real m_unk0x0C;				// +0x0C
	Bool m_unk0x10;				// +0x10
	Bool m_unk0x11;				// +0x11
};
// SIZE 0x14
typedef char ProductionModifierEntry_size[(sizeof(ProductionModifierEntry) == 0x14) ? 1 : -1];

#endif
