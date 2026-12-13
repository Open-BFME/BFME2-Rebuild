// AutoResolveArmorStore.h: the living-world store of named auto-resolve armors.
// Target facts: the store keeps a hash_map keyed by NameKeyType at +0x0C whose node value (+0x08) is
// the armor; find 0x00427217 looks a name up, getDefault 0x0042724D finds "AutoResolve_DefaultArmor".
#pragma once
#ifndef BFME2_AUTORESOLVEARMORSTORE_H
#define BFME2_AUTORESOLVEARMORSTORE_H

#include "Common/SubsystemInterface.h"
#include "Common/NameKeyGenerator.h"
#include "Common/STLTypedefs.h"
#include "GameLogic/AutoResolveArmor.h"

class INI;

class LivingWorldAutoResolveArmorStore : public SubsystemInterface
{
public:
	const AutoResolveArmor *find(const AsciiString &name);							// 0x00427217
	const AutoResolveArmor *getDefault();											// 0x0042724D
	static void parseArmorDefinition(INI *ini);										// 0x00427392

	_STL::hash_map<NameKeyType, AutoResolveArmor *, rts::hash<NameKeyType>, _STL::equal_to<NameKeyType> > m_armors;	// 0x0C
};

extern LivingWorldAutoResolveArmorStore *TheLivingWorldAutoResolveArmorStore;

#endif
