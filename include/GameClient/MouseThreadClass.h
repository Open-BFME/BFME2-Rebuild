// MouseThreadClass: the cursor polling thread owned by W3DMouse.cpp.
// Target facts (retail game.dat): constructor 0x00098D8A calls the ThreadClass
// constructor with no name and stores the vftable 0x00BC86CC; the destructor
// 0x00098D9E calls Stop() before the base destructor; Thread_Function is
// 0x00098DF2. No data members are added beyond ThreadClass (SIZE 0x50).
#pragma once
#include "WWLib/thread.h"

class MouseThreadClass : public ThreadClass
{
public:
	MouseThreadClass() : ThreadClass() {}
	virtual ~MouseThreadClass() { Stop(); }
	virtual void Thread_Function();
};
