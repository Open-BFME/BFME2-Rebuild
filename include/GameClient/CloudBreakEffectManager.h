#pragma once
#ifndef BFME2_CLOUDBREAKEFFECTMANAGER_H
#define BFME2_CLOUDBREAKEFFECTMANAGER_H

#include "Common/SubsystemInterface.h"

class CloudBreakEffectManager : public SubsystemInterface
{
public:
	virtual void loadSunbeamObject();

protected:
	AsciiString m_sunbeamObject;
};

extern CloudBreakEffectManager *TheCloudBreakEffectManager;

#endif
