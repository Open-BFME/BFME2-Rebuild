// ObjectScriptStatusBit.h: the bits of Object's script status byte.
// Only the bit with a read witness is named: WeaponEffectNugget::canAffectObject
// skips its relationship test for an object carrying it.
// Name: Zero Hour's OBJECT_STATUS_SCRIPT_TARGETABLE.
#pragma once
#ifndef BFME2_OBJECTSCRIPTSTATUSBIT_H
#define BFME2_OBJECTSCRIPTSTATUSBIT_H

enum ObjectScriptStatusBit
{
	OBJECT_STATUS_SCRIPT_TARGETABLE = 0x10
};

#endif
