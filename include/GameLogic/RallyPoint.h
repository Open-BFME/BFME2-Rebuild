#pragma once

#include "Common/GameType.h"
#include "Common/Coord3D.h"

class Object;

struct GlobalRallyPointData
{
	Coord3D position;
	Int changed;
};

Int Rva0037747CSetGlobalRallyPoint(Object *object, void *userData);
void Rva003774ABSetGlobalRallyPoint(Object *object, const Coord3D *position);
