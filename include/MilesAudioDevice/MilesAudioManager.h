// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#include "Common/AsciiString.h"
#include "Common/GameAudio.h"
#include "Common/Coord3D.h"

// One Miles 3D provider as enumerated at startup: its name, its handle and
// whether it opened successfully.
struct ProviderInfo
{
	AsciiString name;
	unsigned int id;
	bool m_isValid;
};

enum { MAX_HW_PROVIDERS = 64, PROVIDER_ERROR = 0xFFFFFFFF };

struct AudioAreaCorner
{
	Coord3D m_position;
	bool m_valid;
};

class ScreenToTerrainSet
{
public:
	AudioAreaCorner m_points[5];
};

// Only the members the functions written here touch; the leading block holds
// the vtable and the AudioManager base, the gaps fields not yet recovered.
class MilesAudioManager : public AudioManager
{
public:
	class GlobalVolumeData
	{
	public:
		void refreshAll();
		void ageChanges();
		void updateEnvelope(float milliseconds);
		void setMasterVolume(float volume);
	private:
		char m_earlyFields[152];
		float m_masterVolume;
		float m_envelopeVolume;
		char m_exclusions[12];
		float m_envelopeStart;
		float m_envelopeEnd;
		float m_attackTime;
		float m_holdTime;
		float m_releaseTime;
		float m_envelopeTime;
		bool m_envelopeActive;
		char m_cachedVolumes[195];
		signed char m_changed[6][2][4];
		char m_trailingFields[12];
	};
	void notifyOf2DSampleCompletion();
	void notifyOf3DSampleCompletion();
	const char *name() const;
	void setMaxAmbientStreams();
	unsigned int getProviderIndex(const AsciiString &providerName) const;
	void putPlayingMusicOnStack(int viewType, int transition);
	void moveUpMusicSystems(int musicSystem, int viewType, int transition);
	void rva0005AC61(int viewType, int musicSystem, int transition);
	// AudioManager virtual overrides
	virtual void reset();
	virtual int getViewFocus() const;
	virtual void invalidateListenerPosition();
	virtual int getActiveMusicSystem(int viewType);
	virtual bool isOn(int affect) const;
	virtual void beginDeferredAudioStarts();
	virtual void endDeferredAudioStarts(int skipFade);
	virtual bool isHeadphonesForced() const;
	virtual bool isMusicPlayingFromCD() const;

	virtual void getCameraPosition(Coord3D *position);
	virtual void getScreenToTerrainPositions(ScreenToTerrainSet *positions);

private:
	char m_baseAndEarlyFields[0x678 - 0x10];
	int m_viewFocus;
	char m_postViewFocusPad[0x684 - 0x67c];
	unsigned int m_num2DSamplesPlaying; // 0x684
	unsigned int m_num3DSamplesPlaying; // 0x688
	char m_midFields1[0x69c - 0x68c];
	unsigned short m_maxAmbientStreams; // 0x69C
	bool m_speechOn;
	bool m_soundOn;
	bool m_sound3DOn;
	bool m_musicOn;
	bool m_extraAffectOn;
	bool m_musicPlayingFromCD;
	char m_midFields2[0x6a6 - 0x6a4];
	bool m_headphonesForced;
	char m_postHeadphonesPad[0x6ab - 0x6a7];
	bool m_listenerPositionInvalid; // 0x6AB update recalculates the microphone and clears it
	bool m_deferAudioStarts; // 0x6AC
	char m_pad0x6AD[3];
	int m_skipFadeOnResume; // 0x6B0
	char m_lateFields[0x6cc - 0x6b4];
	ProviderInfo m_provider3D[MAX_HW_PROVIDERS]; // 0x6CC
	unsigned int m_providerCount; // 0x9CC
	unsigned int m_selectedProvider; // 0x9D0
	char m_postProviderPad[0xb3c - 0x9d4];
	int m_activeMusicSystem[3];
	char m_trailingFields[0xc08 - 0xb48];
};
