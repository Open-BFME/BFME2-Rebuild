// The AI's wrapper around one command button's special power.
// Retail facts: the base constructor stores its argument and the table, clears the
// fields after the button, and ends the object at 0x1C; activate passes the button
// to the activating object. The enemy-targeting subclass adds the target's id.
#pragma once
#ifndef BFME2_A_I_SPECIAL_POWER_H
#define BFME2_A_I_SPECIAL_POWER_H

#include <stddef.h>
#include "Common/GameType.h"

class Object;
class CommandButton;

class AISpecialPower
{
public:
	virtual ~AISpecialPower();
	void activate(Object *obj);

protected:
	Int m_unk0x04;									// +0x04; constructor argument
	const CommandButton *m_commandButton;			// +0x08
	UnsignedInt m_unk0x0C;							// +0x0C
	Real m_unk0x10;									// +0x10
	Real m_unk0x14;									// +0x14
	Bool m_unk0x18;									// +0x18
	Bool m_unk0x19;									// +0x19
	Bool m_unk0x1A;									// +0x1A
};
typedef char AISpecialPower_size[(sizeof(AISpecialPower) == 0x1C) ? 1 : -1];

class AISpecialPowerTargetEnemy : public AISpecialPower
{
public:
	void setTargetObject(Object *obj);
	Object *getTargetObject() const;
	void activate(Object *obj);

private:
	ObjectID m_targetID;							// +0x1C
};
typedef char AISpecialPowerTargetEnemy_size[(sizeof(AISpecialPowerTargetEnemy) == 0x20) ? 1 : -1];

#endif
