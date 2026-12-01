// AptRefSlot.h: a single owning slot around an AptRefTarget referent. The slot is
// one pointer; clearing it releases the referent and zeroes the pointer, and
// setting it releases the old referent before retaining the new one.
#pragma once
#ifndef BFME2_APTREFSLOT_H
#define BFME2_APTREFSLOT_H

#include "Apt/AptRef.h"

struct TargetRef00217D4C : public AptRefTarget
{
};

struct Rva002BED91
{
	void clear();
	void set(TargetRef00217D4C *target);

	TargetRef00217D4C *m_target;						// +0x00
};
// SIZE 0x4

#endif
