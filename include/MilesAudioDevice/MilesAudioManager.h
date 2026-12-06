// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#include "Common/AsciiString.h"
#include "Common/GameAudio.h"
#include "MilesAudioDevice/PlayingAudio.h"
#include <list>

// One Miles 3D provider as enumerated at startup: its name, its handle and
// whether it opened successfully.
struct ProviderInfo
{
	AsciiString name;
	unsigned int id;
	bool m_isValid;
};

enum { MAX_HW_PROVIDERS = 64, PROVIDER_ERROR = 0xFFFFFFFF };

// The gaps reserve storage for members that have yet to be recovered.
class MilesAudioManager : public AudioManager
{
public:
	void notifyOf2DSampleCompletion();
	void notifyOf3DSampleCompletion();
	int getNumAvailable2DSamples() const;
	int getNumAvailable3DSamples() const;
	const char *name() const;
	void setMaxAmbientStreams();
	unsigned int getProviderIndex(const AsciiString &providerName) const;
	bool isValidProvider() const;
	bool isPlayingAlready(AudioEventRTS *event);
	bool isObjectPlayingVoice(ObjectID objectID);
	virtual bool isValidAudioEvent(const AudioEventRTS *event) const;
	// AudioManager slots +0x58, +0x104 and +0x108 (GameAudio.h); written here as plain members.
	void invalidateListenerPosition();	// 0x0005116B
	void beginDeferredAudioStarts();	// 0x000515AB
	void endDeferredAudioStarts(int skipFade);	// 0x000515B3

private:
	bool isObjectPlayingVoice(ObjectID objectID, DrawableID drawableID);

	char m_earlyFields[0x67c - sizeof(AudioManager)];
	int m_num2DSamples;
	int m_num3DSamples;
	unsigned int m_num2DSamplesPlaying; // 0x684
	unsigned int m_num3DSamplesPlaying; // 0x688
	char m_midFields1[0x69c - 0x68c];
	unsigned short m_maxAmbientStreams; // 0x69C
	char m_midFields2[0x6ab - 0x69e];
	bool m_listenerPositionInvalid; // 0x6AB update recalculates the microphone and clears it
	bool m_deferAudioStarts; // 0x6AC
	char m_pad0x6AD[3];
	int m_skipFadeOnResume; // 0x6B0
	char m_lateFields[0x6cc - 0x6b4];
	ProviderInfo m_provider3D[MAX_HW_PROVIDERS]; // 0x6CC
	unsigned int m_providerCount; // 0x9CC
	unsigned int m_selectedProvider; // 0x9D0
	char m_playingListPad[0xa40 - 0x9d4];
	_STL::list<PlayingAudioRef> m_playingSounds;
	_STL::list<PlayingAudioRef> m_playing3DSounds;
};
