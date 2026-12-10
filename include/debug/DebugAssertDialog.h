// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// DebugAssertDialog.h: what the assert dialog hands its watchdog thread (debug_except.cpp).
#pragma once
#ifndef BFME2_DEBUGASSERTDIALOG_H
#define BFME2_DEBUGASSERTDIALOG_H

#include <windows.h>

// The process whose other threads the dialog suspended and the way back to resuming them.
struct AssertDialogThreads
{
	DWORD processId;
	DWORD threadId;
	HANDLE (WINAPI *openThread)(DWORD, BOOL, DWORD);
	HANDLE snapshot;
};

#endif
