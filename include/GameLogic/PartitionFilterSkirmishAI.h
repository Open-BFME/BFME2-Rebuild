#pragma once
#include "GameLogic/PartitionFilter.h"
class SkirmishAI;
// Accepts the objects a skirmish brain's tactical AI considers worth an attack-move reaction for m_object.
// Target fact: allow 0x00261535 (slot 1) is false unless m_object has an AI whose state is 0x21, then
// asks the brain's tactical AI whether the candidate is a valid enemy for m_object.
class PartitionFilterSkirmishAI : public PartitionFilter
{
public:
 PartitionFilterSkirmishAI(Object *object, SkirmishAI *brain) : m_object(object), m_brain(brain) {}
 virtual bool allow(Object *);

 Object *m_object;	// 0x08
 SkirmishAI *m_brain;	// 0x0C
};
// SIZE 0x10
