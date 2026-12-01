// AnimationSoundModuleManager.h: the subsystem that schedules
// AnimationSoundClientBehavior updates, and the INI block that tunes it
// (AnimationSoundClientBehaviorGlobalSetting).
#pragma once
#ifndef BFME2_ANIMATIONSOUNDMODULEMANAGER_H
#define BFME2_ANIMATIONSOUNDMODULEMANAGER_H

#include "Common/SubsystemInterface.h"
#include "Common/GameType.h"
#include "Common/Coord3D.h"

class AnimationSoundClientBehavior;
class INI;

// Keeps every AnimationSoundClientBehavior on one of two intrusive lists (the
// behavior's own next/prev links): the dirty list it walks each frame, and the
// clean list it moves back once the microphone has travelled far enough.
class AnimationSoundModuleManager : public SubsystemInterface
{
public:
	AnimationSoundModuleManager();
	virtual ~AnimationSoundModuleManager();

	virtual void init() {}
	virtual void reset() {}
	virtual void update();

	void addBehavior(AnimationSoundClientBehavior *behavior);
	void removeBehavior(AnimationSoundClientBehavior *behavior);
	void markDirty(AnimationSoundClientBehavior *behavior);
	void markClean(AnimationSoundClientBehavior *behavior);

private:
	AnimationSoundClientBehavior *m_dirtyHead;
	AnimationSoundClientBehavior *m_dirtyTail;
	AnimationSoundClientBehavior *m_cleanHead;
	AnimationSoundClientBehavior *m_cleanTail;
	Int m_behaviorCount;
	Coord3D m_lastMicrophonePosition;
};
// SIZE 0x2C

extern AnimationSoundModuleManager *TheAnimationSoundModuleManager;

struct AnimationSoundClientBehaviorGlobalSetting
{
	Real m_minMicrophoneDistanceToDirty;
};

extern AnimationSoundClientBehaviorGlobalSetting TheAnimationSoundClientBehaviorGlobalSetting;

void parseAnimationSoundClientBehaviorGlobalSetting(INI *ini);

#endif
