// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#include "Common/AsciiString.h"
#include "Common/GameAudio.h"
#include "Common/Coord3D.h"
#include "sys_util/Synchronization.h"

class INI;
class GameFont;
class DisplayString;

// The window constructor stores the font and creates a display string for it.
// Only the leading members are identified here.
class SubTitleWindow
{
public:
	~SubTitleWindow();
	bool hasActiveSubtitles() const;

private:
	DisplayString *m_displayString;
	GameFont *m_font;
	char m_remainingFields[0x6c - 8];
};

// The device constructs its critical section after the thread state.
class MilesAudioDevice
{
private:
	char m_threadFields[0x38];

public:
	CriticalSection m_criticalSection;
};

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
	bool operator==(const AudioAreaCorner &that) const;
	bool operator!=(const AudioAreaCorner &that) const;
	Coord3D m_position;
	bool m_valid;
};

class ScreenToTerrainSet
{
public:
	bool isSameAs(ScreenToTerrainSet &other);
	AudioAreaCorner m_points[5];
};

// A view's listener distance falloff; only the members read here.
struct MicrophoneSettings
{
	char m_leadingFields[0x1c];
	float m_falloffStart;
	float m_falloffStartSquared;
	float m_falloffEnd;
	float m_falloffEndSquared;
	float m_maxAttenuation;
};

// Only the members the functions written here touch; the leading block holds
// the vtable and the AudioManager base, the gaps fields not yet recovered.
class MilesAudioManager : public AudioManager
{
public:
	class GlobalVolumeData
	{
	public:
		// The four volumes a sound of one channel and placement plays at.
		struct ChannelVolumes
		{
			float m_values[4];
		};
		static void setGlobalSystemVolume(int channel, float volume);
		static void refreshChannelInAllViews(int channel);
		static void refreshPlacementInAllViews(int placement);
		static void refreshAllViews();
		static void disableAllVolumes();
		static void enableAllVolumes();
		void refreshPair(int channel, int placement);
		void refreshChannel(int channel);
		void refreshPlacement(int placement);
		// Refreshing every channel and placement only recomputes cached gains.
		void refreshAll() throw();
		void markAllChanged();
		unsigned char hasVolumeChanged(const AudioEventInfoRef &info, int placement);
		void updateDistanceAttenuation(const MicrophoneSettings *settings, const Coord3D *offset);
		void ageChanges();
		void updateEnvelope(float milliseconds);
		void setMasterVolume(float volume);
		void startEnvelope(float start, float end, float attack, float hold, float release);
		void setVolumes(float volume, unsigned char affect);
	private:
		int m_myViewFocus;
		float m_volumes[6][2];
		float m_channelProducts[6];
		char m_channelRequests[0x94 - 0x4c];
		float m_distanceAttenuation;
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
		ChannelVolumes m_cachedVolumes[6][2];
		signed char m_changed[6][2][4];
		char m_trailingFields[12];
	};
	void notifyOf2DSampleStart();
	void notifyOf3DSampleStart();
	void notifyOf2DSampleCompletion();
	void notifyOf3DSampleCompletion();
	const char *name() const;
	void setMaxAmbientStreams();
	void internalSetReverbRoomType(int type) throw();
	unsigned int getProviderIndex(const AsciiString &providerName) const;
	void putPlayingMusicOnStack(int viewType, int transition);
	void moveUpMusicSystems(int musicSystem, int viewType, int transition);
	void rva0005AC61(int viewType, int musicSystem, int transition);
	int getAvailable2DSamples() const;
	int getAvailable3DSamples() const;
	int getStreamCount() const;
	bool isProviderSelected() const;
	unsigned int getSelectedProvider() const;
	AudioHandle nextHandle();
	void advanceMusicTrack(int previous);
	void loadAudioSettings(INI *ini);
	void loadDefaultAudioDefinitions(INI *ini);
	unsigned char loadAudioDefinitions(INI *ini);
	bool isVoicePlayingFor(ObjectID objectID, DrawableID drawableID);
	bool isDrawableSpeaking(DrawableID drawableID);
	bool isObjectSpeaking(ObjectID objectID);
	bool isOwnerSpeaking(AudioEventRTS *event);
	// AudioManager virtual overrides
	virtual void reset();
	virtual void setVolumeEnvelope(float start, float end, float attack, float hold,
		float release, int viewType);
	virtual void clearReverbRoomType();
	virtual bool hasActiveSubtitles();
	virtual void destroySubtitleWindow();
	virtual void lockAudioDevice();
	virtual void unlockAudioDevice();
	virtual int getViewFocus() const;
	virtual void invalidateListenerPosition();
	virtual int getActiveMusicSystem(int viewType);
	virtual bool isOn(int affect) const;
	virtual void beginDeferredAudioStarts();
	virtual void endDeferredAudioStarts(int skipFade);
	virtual bool isHeadphonesForced() const;
	virtual bool isMusicPlayingFromCD() const;

	virtual bool isValidAudioEvent(const AudioEventRTS *event) const;
	virtual AudioHandle allocateNewHandle();
	virtual void nextMusicTrack();
	virtual void prevMusicTrack();
	virtual void setOn(bool on, int affect);
	virtual void setVolumeForView(float volume, int affect, int viewType);

	virtual void getCameraPosition(Coord3D *position);
	virtual void getScreenToTerrainPositions(ScreenToTerrainSet *positions);
	virtual bool isOnScreen(const Coord3D *position);
	virtual unsigned char isHiddenByShroud(AudioEventRTS *event);
	virtual float getFrameMilliseconds();
	virtual void loadAudioINIFiles();
	virtual bool killAudioEventImmediately(unsigned int handle);
	virtual bool isMusicAlreadyLoaded() const;
	virtual void onAudioLODChanged();
	virtual void init();
	virtual void update();
	virtual void xfer(Xfer *xfer);
	virtual void setViewFocus(int viewType);
	virtual void removePlayingAudio(const AsciiString &name, int views);

private:
	char m_earlyFieldsBeforeLastFrame[0x94 - 0x10];
	unsigned int m_lastFrameCount;
	char m_earlyFieldsAfterLastFrame[0xd0 - 0x98];
	AudioHandle m_nextHandle;
	char m_handleMapsAndLists[0x12c - 0xd4];
	GlobalVolumeData m_volumeData[3];
	int m_viewFocus;
	unsigned int m_num2DSamples;
	unsigned int m_num3DSamples;
	unsigned int m_num2DSamplesPlaying; // 0x684
	unsigned int m_num3DSamplesPlaying; // 0x688
	int m_streamCount; // Sample pool initialization copies StreamCount from the audio settings.
	char m_midFields1[0x69c - 0x690];
	unsigned short m_maxAmbientStreams; // 0x69C
	bool m_speechOn;
	bool m_soundOn;
	bool m_sound3DOn;
	bool m_musicOn;
	bool m_extraAffectOn;
	bool m_musicPlayingFromCD;
	char m_padBeforeViewFocusChanged[0x6a5 - 0x6a4];
	bool m_viewFocusChanged;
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
	Mutex m_mutex;
	char m_postMutexPad[0xb3c - 0x9dc];
	int m_activeMusicSystem[3];
	char m_lateFields2[0xb90 - 0xb48];
	MilesAudioDevice *m_device;
	char m_postDeviceFields[0xbe4 - 0xb94];
	int m_reverbRoomType;
	SubTitleWindow *m_subtitleWindow;
	char m_trailingFields[0xc08 - 0xbec];

protected:
	virtual void loadPostProcess();
};
