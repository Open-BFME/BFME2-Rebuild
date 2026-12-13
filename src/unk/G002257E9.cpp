#include "debug/Debug.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002257E9 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x002257E9 size=9 name=?Rva002257E9OrValues@@YAIII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned int Rva002257E9OrValues(unsigned int a, unsigned int b)
{
	return a | b;
}

// FUNCTION: BFME2 0x002257F2 size=9 name=?Rva002257F2AndValues@@YAIII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned int Rva002257F2AndValues(unsigned int a, unsigned int b)
{
	return a & b;
}

// FUNCTION: BFME2 0x002257FB size=188 name=?Rva000B5EC0FilterText@@YAPAVRva000B5EC0TextOutput@@PAV1@PBI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002258B7 size=285 name=?bfmeAppendAudioAffect@@YAPAVBfmeTextOutput@@PAV1@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Debug *bfmeAppendAudioAffect(Debug *out, unsigned int flags)
{
	if (flags == 0) {
		*out << "NONE";
		return out;
	}
	bool wrote = false;
	if (flags & 0x1) {
		*out << "AudioAffect_Music";
		flags &= ~0x1u;
		wrote = true;
	}
	if (flags & 0x2) {
		if (wrote)
			*out << "|";
		*out << "AudioAffect_Sound";
		flags &= ~0x2u;
		wrote = true;
	}
	if (flags & 0x4) {
		if (wrote)
			*out << "|";
		*out << "AudioAffect_Sound3D";
		flags &= ~0x4u;
		wrote = true;
	}
	if (flags & 0x8) {
		if (wrote)
			*out << "|";
		*out << "AudioAffect_Speech";
		flags &= ~0x8u;
		wrote = true;
	}
	if (flags & 0x10) {
		if (wrote)
			*out << "|";
		*out << "AudioAffect_AmbientStream";
		flags &= ~0x10u;
		wrote = true;
	}
	if (flags & 0x20) {
		if (wrote)
			*out << "|";
		*out << "AudioAffect_SystemSetting";
		flags &= ~0x20u;
		wrote = true;
	}
	if (flags != 0) {
		if (wrote)
			*out << "|";
		*out << "UKNOWN (" << (int)flags << ")";
	}
	return out;
}

// FUNCTION: BFME2 0x002259E8 size=7 name=?get@Rva002259E8ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002259EF size=4 name=?get@AIAttackApproachTargetState@@UBEEXZ evidence=X:proven (vtable) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002259F3 size=25 name=?rva002259F3@GameLogic@@QBEHXZ evidence=X:proven (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00225A0C size=19 name=?Rva00225A0C@@YAXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void ExecuteDebugFrameCommands(int frame)
{
	theDebug->ExecuteFrameCommands(frame);
}

// FUNCTION: BFME2 0x00225A1F size=14 name=?rva00225A1F@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void UpdateDebug()
{
	theDebug->Update();
}

// FUNCTION: BFME2 0x00225A4C size=4 name=?get@Rva00225A4CByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00225A81 size=18 name=?rva00225A81@Rva00225A81@@QAEXABURva002226A2Pair@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00225A93 size=5 name=?Rva00225A93Get@@YAHHHHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00225A93Get(int a, int b, int c, int d, int e)
{
	return e;
}

