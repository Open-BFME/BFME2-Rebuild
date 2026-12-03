// AutoResolveArmorEntry.h: one AutoResolveArmor entry of a ThingTemplate's Object block.
// Target facts: the entry's field table names Armor at +0, RequiredUpgrades at +4 and
// ExcludedUpgrades at +0x84; the out-of-line constructor clears the armor and constructs
// both masks, and the entry vector grows in steps of 0x104.
#pragma once
#ifndef BFME2_AUTO_RESOLVE_ARMOR_ENTRY_H
#define BFME2_AUTO_RESOLVE_ARMOR_ENTRY_H

#include <stddef.h>
#include "Common/UpgradeMaskType.h"

class INI;
class LivingWorldAutoResolveArmor;

// The Armor field's parser: looks the named armor up in the living-world armor store.
void Rva00427294Parse(INI *ini, void *instance, void *store, const void *userData);

struct AutoResolveArmorEntry
{
	AutoResolveArmorEntry();

	const LivingWorldAutoResolveArmor *m_armor;		// +0x0 Armor
	UpgradeMaskType m_requiredUpgrades;				// +0x4 RequiredUpgrades
	UpgradeMaskType m_excludedUpgrades;				// +0x84 ExcludedUpgrades
};
typedef char AutoResolveArmorEntry_off_m_requiredUpgrades[(offsetof(AutoResolveArmorEntry, m_requiredUpgrades) == 0x4) ? 1 : -1];
typedef char AutoResolveArmorEntry_off_m_excludedUpgrades[(offsetof(AutoResolveArmorEntry, m_excludedUpgrades) == 0x84) ? 1 : -1];
// SIZE 0x104
typedef char AutoResolveArmorEntry_size[(sizeof(AutoResolveArmorEntry) == 0x104) ? 1 : -1];

#endif
