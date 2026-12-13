// ModelConditionInfo.h: the scripted model draw's per-condition records (Zero Hour's
// ModelConditionInfo, which BFME 2 splits in two).
//  - ModelSMConditionInfo is the INI-side record: model names and the turret list. Its
//    validateTurretInfo looks the turret bones up in the loaded model's record.
//  - ModelConditionInfo is that loaded model's record; it answers findPristineBone.
// Only the members the written bodies use are declared; the layouts are not recovered.
#pragma once
#ifndef BFME2_MODELCONDITIONINFO_H
#define BFME2_MODELCONDITIONINFO_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/NameKeyGenerator.h"
#include <vector>
#include <stddef.h>

class Matrix3D;
class Coord3D;
class INI;

struct ModelConditionInfo
{
	static void parseRealRange(INI *ini, void *instance, void *store, const void *userData);
	// The bone's pristine transform, or NULL when the model has no such bone; the bone
	// index goes to boneIndex when it is given (0 when the bone is missing).
	const Matrix3D *findPristineBone(NameKeyType boneName, Int *boneIndex) const;
	// The bone's pristine position; the origin and false when the model has no such bone.
	Bool findPristineBonePos(NameKeyType boneName, Coord3D *pos) const;

	UnsignedByte m_leadingFields[0x24];
	Real m_animMinSpeedFactor;
	Real m_animMaxSpeedFactor;
};

struct ModelSMConditionInfo
{
	struct TurretInfo
	{
		NameKeyType m_turretAngleNameKey;
		NameKeyType m_turretPitchNameKey;
		Real m_turretArtAngle;
		Real m_turretArtPitch;
		Int m_turretAngleBone;
		Int m_turretPitchBone;
	};
	enum { MAX_TURRETS = 1 };

	const AsciiString &getModelName() const;
	void validateTurretInfo(const ModelConditionInfo *bones);

	UnsignedByte m_unk0x00[0x4C];
	std::vector<AsciiString> m_modelName;							// 0x4C, the first entry is the model's name
	UnsignedByte m_unk0x58[0x5C - 0x58];
	AsciiString m_buttonImageName;
	AsciiString m_portraitImageName;
	UnsignedByte m_padBeforeTurrets[0xD0 - 0x64];
	std::vector<TurretInfo> m_turrets;								// 0xD0
	UnsignedByte m_unk0xDC[0xF5 - 0xDC];
	Bool m_turretsValid;											// 0xF5
};

typedef char ModelSMConditionInfo_off_m_modelName[(offsetof(ModelSMConditionInfo, m_modelName) == 0x4C) ? 1 : -1];
typedef char ModelSMConditionInfo_off_m_turrets[(offsetof(ModelSMConditionInfo, m_turrets) == 0xD0) ? 1 : -1];
typedef char ModelSMConditionInfo_off_m_turretsValid[(offsetof(ModelSMConditionInfo, m_turretsValid) == 0xF5) ? 1 : -1];
typedef char ModelSMConditionInfo_TurretInfo_size[(sizeof(ModelSMConditionInfo::TurretInfo) == 0x18) ? 1 : -1];

#endif
