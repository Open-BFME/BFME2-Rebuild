// AptUtils.h: Apt path helpers shared by the setup screens, and the Apt callback holder.
#pragma once
#ifndef BFME2_APTUTILS_H
#define BFME2_APTUTILS_H

#include "Common/GameType.h"

// A reference-counted holder for a plain function pointer that the engine invokes with three integers. Retail vtable
// slots: 0 the shared deleting destructor, 1 invoke. The count is at +4 and the function pointer at +8; the
// constructors and the destructor are not written.
class CallbackImpl
{
public:
	virtual ~CallbackImpl();
	virtual void invoke(Int first, Int second, Int third);

private:
	Int m_refCount;
	void (*m_function)(Int, Int, Int);
};

void PlaySound(const char *name);	// plays the audio event with this name
const char *bfmePathLeafAfterMarker(const char *path);		// 0x00412889: the text after the last '~' or '/' of a gadget path

#endif
