// A lone Real member with the two out-of-line writers retail emits for it, one of
// which returns the object. The owning class is not identified.
#pragma once
#ifndef BFME2_LONEREALFIELD_H
#define BFME2_LONEREALFIELD_H

#include "Common/GameType.h"

class LoneRealField
{
public:
	LoneRealField *initialize(Real value);
	void set(Real value);

	Real m_value;
};

#endif
