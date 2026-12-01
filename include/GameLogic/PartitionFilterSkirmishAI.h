#pragma once
#include "GameLogic/PartitionFilter.h"
class Object;
class SkirmishAI;
// The partition filter a skirmish brain's attack-move scan uses: accepts the enemies its tactical AI would attack-move on
// while m_obj's AI is in the attack-move state. Built inline (comdat constructor) by the AI's attack-move search.
class PartitionFilterSkirmishAI : public PartitionFilter
{
public:
 PartitionFilterSkirmishAI(Object *obj, SkirmishAI *skirmishAI) : m_obj(obj), m_skirmishAI(skirmishAI) {}
 virtual bool allow(Object *);
 Object *m_obj;	// 0x08
 SkirmishAI *m_skirmishAI;	// 0x0C
};
// SIZE 0x10
