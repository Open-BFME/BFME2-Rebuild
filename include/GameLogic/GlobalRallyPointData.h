// GlobalRallyPointData.h: the user data of the global rally point walk.
// Target facts: the Player::iterateObjects callback passes the address of the leading
// point to the rally point routine and increments the count that follows it when that
// routine succeeds. The type name is not recovered.
#pragma once
#ifndef BFME2_GLOBALRALLYPOINTDATA_H
#define BFME2_GLOBALRALLYPOINTDATA_H

#include <stddef.h>
#include "Common/Coord3D.h"

struct GlobalRallyPointData
{
	Coord3D position;
	Int count;			// objects that took the rally point
};

typedef char GlobalRallyPointDataSize[(sizeof(GlobalRallyPointData) == 16) ? 1 : -1];
typedef char GlobalRallyPointDataCountOffset[(offsetof(GlobalRallyPointData, count) == 12) ? 1 : -1];

#endif
