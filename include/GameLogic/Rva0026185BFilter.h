#pragma once
#include "GameLogic/PartitionFilter.h"
// Accepts living objects that have an AI update and whose AI answers the same as m_flag to one query.
class Rva0026185BFilter : public PartitionFilter
{
public:
 Rva0026185BFilter(bool flag) : m_flag(flag) {}
 virtual bool allow(Object *);

 bool m_flag;	// 0x08
};
// SIZE 0x0C
