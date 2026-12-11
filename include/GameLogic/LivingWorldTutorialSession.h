// LivingWorldTutorial: the World at War tutorial's scripted phases.
#pragma once
#ifndef BFME2_LIVINGWORLDTUTORIALSESSION_H
#define BFME2_LIVINGWORLDTUTORIALSESSION_H

#include "Common/GameType.h"

namespace LivingWorldTutorial
{
	class SessionTask
	{
	public:
		void create();
	};

	class PhaseSession
	{
	public:
		void createTaskAfterAudio();
		void update();
		bool isAudioPlaying();
		bool hasActiveTask();
		unsigned char isComplete();

	private:
		unsigned char m_unk0x00[0x14];
		SessionTask *m_task;			// +0x14
		Bool m_taskCreated;				// +0x18
	};
}

#endif
