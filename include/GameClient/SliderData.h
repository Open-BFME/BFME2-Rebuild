// SliderData.h: the slider gadget's user data (Zero Hour's SliderData).
// The list box updates the range and thumb travel; the slider factory also copies the current position.
#pragma once
#ifndef BFME2_SLIDERDATA_H
#define BFME2_SLIDERDATA_H

#include "Common/GameType.h"

struct _SliderData
{
	Int m_minVal;			// +0x0
	Int m_maxVal;			// +0x4
	Real m_numTicks;
	Int m_position;
};

#endif
