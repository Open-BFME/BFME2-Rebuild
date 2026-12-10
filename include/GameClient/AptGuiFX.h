// AptGuiFX.h: the Apt GUI effects holder (the tooltip display string and the message boxes). Every member is static: the
// class has no data of its own (the tooltip string, the tooltip level owner and the "initialised" flag are globals).
//
// Target facts (retail game.dat, RVAs): OnInitialized 0x003808E8 sets the byte global the map names g_Va00E022E0 (VA 0x00E022E0);
// Init 0x00380B0C, MoveToolTip 0x003807F3 and ShowToolTip 0x003808F0 are the other statics the map spells as AptGuiFX members.
#pragma once
#ifndef BFME2_APTGUIFX_H
#define BFME2_APTGUIFX_H

#include "Apt/AptRef.h"

class AsciiString;
class UnicodeString;

class AptGuiFX
{
public:
	static void OnInitialized(const char *);							// Marks the effects initialised
	static void MoveToolTip(float x, float y);
	static void ShowToolTip(UnicodeString *, AsciiString *, int, bool, int);
	static void Init();
};

// The Apt callback objects this unit registers: a reference-counted target whose one extra virtual forwards the
// Apt arguments to a plain function.
class AptIntCallback : public AptRefTarget
{
public:
	virtual void call(int value);

	void (*m_function)(int);	// +0x08
};

class BfmeThingDD : public AptRefTarget
{
public:
	virtual void bfmeGoDD(int a, int b, int c, int d);

	void (*m_function)(int, int, int, int);	// +0x08
};

#endif
