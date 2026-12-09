// LivingWorldMovieBeacon.h: a map beacon a campaign act places to start a movie (SIZE 0x18). LivingWorldLogic keeps
// the beacons in its beacon vector and finds them by id or by event name; playing one removes it.
#pragma once
#ifndef BFME2_LIVINGWORLDMOVIEBEACON_H
#define BFME2_LIVINGWORLDMOVIEBEACON_H

#include "Common/AsciiString.h"
#include "Common/Coord2D.h"

struct LivingWorldMovieBeacon
{
	Coord2D m_position;			// +0x00
	Int m_id;				// +0x08, the beacon object's id
	AsciiString m_movieName;		// +0x0C
	AsciiString m_eventName;		// +0x10
	Bool m_playNextActAfterMovie;		// +0x14, playing the movie lets the campaign advance to its next act
};

#endif
