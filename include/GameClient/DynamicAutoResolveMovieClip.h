#pragma once

#include "Common/GameAudio.h"
#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD
{
class DynamicAutoResolveMovieClip
{
public:
	class Impl;

	DynamicAutoResolveMovieClip(int level, const AsciiString &name, const UnicodeString &regionName,
	                            int allyCount, int enemyCount);
	virtual ~DynamicAutoResolveMovieClip();
	virtual void OnOpen() = 0;
	virtual void OnClosed() = 0;
	virtual void OnSkipButtonClicked() = 0;
	virtual void OnAllyPanelLoaded(int index, int level, const AsciiString &name) = 0;
	virtual void OnAllyPanelUnloaded(int index) = 0;
	virtual void OnEnemyPanelLoaded(int index, int level, const AsciiString &name) = 0;
	virtual void OnEnemyPanelUnloaded(int index) = 0;

	void SetResult(int result);
	void FadeOut();

private:
	Impl *m_impl;
};

class DynamicAutoResolveMovieClip::Impl
{
public:
	typedef void (DynamicAutoResolveMovieClip::*PanelLoadedCallback)(int, int, const AsciiString &);
	typedef void (DynamicAutoResolveMovieClip::*PanelUnloadedCallback)(int);

	Impl(DynamicAutoResolveMovieClip *owner, int level, const AsciiString &name,
	     const UnicodeString &regionName, int allyCount, int enemyCount);

	void OnOpen(const char *path);
	void OnClosed(const char *path);
	void OnSkipButtonClicked(const char *path);
	void OnPanelLoaded(const char *params, PanelLoadedCallback callback);
	void OnPanelUnloaded(const char *path, PanelUnloadedCallback callback);
	void OnAllyPanelLoaded(const char *params);
	void OnEnemyPanelLoaded(const char *params);
	void OnAllyPanelUnloaded(const char *path);
	void OnEnemyPanelUnloaded(const char *path);
	void SetResult(int result);
	void FadeOut();
	void stopSound();

private:
	DynamicAutoResolveMovieClip *m_owner;
	int m_level;
	AsciiString m_name;
	UnicodeString m_regionName;
	AptCommandMapAdder m_commands;
	int m_state;
	int m_result;
	AudioHandle m_audioHandle;
};

typedef char DynamicAutoResolveMovieClip_size[(sizeof(DynamicAutoResolveMovieClip) == 8) ? 1 : -1];
typedef char DynamicAutoResolveMovieClip_Impl_size[(sizeof(DynamicAutoResolveMovieClip::Impl) == 0x28) ? 1 : -1];
}
