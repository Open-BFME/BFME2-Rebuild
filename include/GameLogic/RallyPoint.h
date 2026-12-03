// RallyPoint.h: the rally point commands GameLogicDispatch.cpp carries out.
#pragma once
#ifndef BFME2_RALLYPOINT_H
#define BFME2_RALLYPOINT_H

#include "Common/Coord3D.h"
#include "Common/GameType.h"

class AIGroup;
class Object;

// What the global rally point command hands to each of the player's objects.
struct GlobalRallyPointData
{
	Coord3D position;
	Int numChanged;		// how many buildings took the new point
};

// Sets one object's rally point. A position source replaces the position and skips the path check.
Bool Rva0037711ADoSetRallyPoint(Object *obj, const Coord3D *pos, Bool showFeedback, Object *positionSource);
// Sets the rally point of all of the object's owner's buildings that take the global one.
void Rva003774ABSetGlobalRallyPoint(Object *obj, const Coord3D *pos);
// The first object of the selection, or null when nothing is selected.
Object *__fastcall getSingleObjectFromSelection(const AIGroup *currentlySelectedGroup);

#endif
