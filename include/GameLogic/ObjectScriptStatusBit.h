// ObjectScriptStatusBit.h: the bits of Object's script status byte.
// Only the bits with a read witness are named: WeaponEffectNugget::canAffectObject
// skips its relationship test for an object carrying TARGETABLE, and
// Object::setScriptStatus turns DISABLED and UNPOWERED into the matching disabled types.
// Names and values: Zero Hour's ObjectScriptStatusBit.
#pragma once
#ifndef BFME2_OBJECTSCRIPTSTATUSBIT_H
#define BFME2_OBJECTSCRIPTSTATUSBIT_H

enum ObjectScriptStatusBit
{
	OBJECT_STATUS_SCRIPT_DISABLED = 0x01,
	OBJECT_STATUS_SCRIPT_UNPOWERED = 0x02,
	OBJECT_STATUS_SCRIPT_TARGETABLE = 0x10
};

#endif
