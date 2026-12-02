// LivingWorldXfer.h: save-game transfers of War of the Ring ids and enumerated values. Each hands the value to
// Xfer::XferEnum under its type name, 4 bytes (the name literal is the evidence for each one).
#pragma once
#ifndef BFME2_LIVINGWORLDXFER_H
#define BFME2_LIVINGWORLDXFER_H

#include "Common/GameType.h"

class Xfer;

void XferLivingWorldPlayerID(Xfer *xfer, Int *id);			// "LivingWorldPlayerID"
void XferLivingWorldRegionID(Xfer *xfer, Int *id);			// "LivingWorldRegionID"
void XferGameDifficulty(Xfer *xfer, Int *difficulty);			// "GameDifficulty"

#endif
