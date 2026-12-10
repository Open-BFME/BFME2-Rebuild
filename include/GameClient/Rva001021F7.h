// Rva001021F7.h: a full-screen effect singleton (the map's spelling; 0x20 bytes).
// Target facts: Rva00102215Get creates it on first use. W3DView::draw renders it instead of the glow
// passes when the pointer at +0x00 is set, and render forwards to that pointer's own method.
#pragma once
#ifndef BFME2_RVA001021F7_H
#define BFME2_RVA001021F7_H

#include "Common/GameType.h"

class Rva001164AA;

class Rva001021F7
{
public:
	Rva001021F7();
	Bool isActive() const { return m_effect != 0; }
	void render();							// the map gives this method its own class

private:
	Rva001164AA *m_effect;					// +0x00
	UnsignedByte m_unk0x04[0x1C];			// +0x04
};

Rva001021F7 *Rva00102215Get();

#endif
