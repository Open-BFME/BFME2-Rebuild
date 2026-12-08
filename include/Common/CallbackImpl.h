// CallbackImpl: a reference-counted holder for a plain function pointer that the engine invokes with three integers. Retail vtable slots: 0 the shared
// deleting destructor, 1 invoke. The count is at +4 and the function pointer at +8; the constructors and the destructor are not written.
#pragma once
#ifndef BFME2_CALLBACKIMPL_H
#define BFME2_CALLBACKIMPL_H

#include "Common/GameType.h"

class CallbackImpl
{
public:
	virtual ~CallbackImpl();
	virtual void invoke(Int first, Int second, Int third);

private:
	Int m_refCount;
	void (*m_function)(Int, Int, Int);
};

#endif
