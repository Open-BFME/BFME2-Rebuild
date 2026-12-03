// Win32GameEngine.h: the Win32 flavour of GameEngine. It owns the previous
// SetErrorMode result at +0x60, directly after the GameEngine base.
#pragma once

#include <windows.h>
#include "Common/GameEngine.h"

class Win32GameEngine : public GameEngine
{
public:
	Win32GameEngine();
	virtual ~Win32GameEngine();
	virtual void reset();
	virtual void update();
	virtual void shutdown();
	virtual void serviceWindowsOS();

protected:
	virtual GameLogic *createGameLogic();
	virtual GameClient *createGameClient();
	virtual ModuleFactory *createModuleFactory();
	virtual ThingFactory *createThingFactory();
	virtual FunctionLexicon *createFunctionLexicon();
	virtual Radar *createRadar();
	virtual FXParticleSystemManager *createFXParticleSystemManager();
	virtual AudioManager *createAudioManager();
	virtual AptPlayer *createAptPlayer();

private:
	UINT m_previousErrorMode;
};
