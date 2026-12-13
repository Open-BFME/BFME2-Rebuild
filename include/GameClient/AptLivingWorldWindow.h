// AptLivingWorldWindow.h: the War of the Ring map window embedded in Apt lobby and campaign screens.
#pragma once
#ifndef BFME2_APTLIVINGWORLDWINDOW_H
#define BFME2_APTLIVINGWORLDWINDOW_H

#include <stddef.h>
#include "Common/Vector.h"
#include "GameClient/GameWindow.h"

class AptMapPreview;
class LivingWorldCampaign;
class LivingWorldRegion;

struct RegionMouseoverEvent
{
	unsigned char m_unk00[0x1C];
	LivingWorldRegion *m_region;
};

class LivingWorldRegionListenerList
{
public:
	void append(AptMapPreview *listener);
	void remove(AptMapPreview *listener);

private:
	_STL::vector<AptMapPreview *> m_listeners;
	int m_activeIndex;
};

class AptLivingWorldWindow : public GameWindow
{
public:
	void SelectCampaign(int campaign);

	unsigned char m_unk218[0x280 - sizeof(GameWindow)];
	LivingWorldRegionListenerList m_regionListeners;
	unsigned char m_unk290[0x0C];
	LivingWorldCampaign *m_campaign;
};
typedef char AptLivingWorldWindowListenersOffset[offsetof(AptLivingWorldWindow, m_regionListeners) == 0x280 ? 1 : -1];
typedef char AptLivingWorldWindowCampaignOffset[offsetof(AptLivingWorldWindow, m_campaign) == 0x29C ? 1 : -1];

#endif
