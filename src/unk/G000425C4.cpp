#include "GameClient/Display.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000425C4 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000425C4 size=7 name=?get@Rva000425C4PtrChaseField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000425CB size=58 name=?rva000425CB@Rva000425CB@@QAEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00042605 size=58 name=?rva00042605@Rva000425CB@@QAEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0004263F size=72 name=?rva0004263F@Display@@QAEXMMMMH@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
void Display::rva0004263F(float x, float y, float width, float height, int color)
{
	slot53();
	drawFillRect(x, y, width, height, color);
	slot64();
}

// FUNCTION: BFME2 0x00042687 size=5 name=?disable@Rva00042687ByteSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
