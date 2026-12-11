// AnimConditionInfo.h: one model condition's animation choices in W3DScriptedModelDraw.
// Target facts: pickRandomAnimation 0x000B4A1C reads the animation vector at +0x50
// (64-byte entries, the selection weight at +0x30 of each).
#pragma once
#ifndef BFME2_ANIMCONDITIONINFO_H
#define BFME2_ANIMCONDITIONINFO_H

#include "Common/GameType.h"
#include <vector>

struct AnimationChoice
{
	UnsignedByte m_unk0x00[0x30];
	Int m_weight;				// +0x30
	UnsignedByte m_unk0x34[0x0C];
};
typedef char AnimationChoiceSize[(sizeof(AnimationChoice) == 0x40) ? 1 : -1];

class AnimConditionInfo
{
public:
	// The index of a random animation whose weight (the one at avoid counts one less) is picked, 0 when there
	// are fewer than two to choose from.
	Int pickRandomAnimation(Int avoid, Int maximum);

	UnsignedByte m_unk0x00[0x50];
	_STL::vector<AnimationChoice> m_animations;		// +0x50
};

#endif
