// BuildQueueDetailsPanel.h: build queue details panel of the strategic in-game UI.
// Member names are invented from use.
#pragma once
#ifndef BFME2_BUILDQUEUEDETAILSPANEL_H
#define BFME2_BUILDQUEUEDETAILSPANEL_H

class BuildQueueIconListener;

namespace StrategicInGameUI {
namespace BuildQueueDetailsPanel {

// The queue owner the panel is showing; only its identifier is read here.
struct QueueOwner
{
	char m_pad00[0x18];
	int m_id;
};

}
}

namespace StrategicHUD {

class BuildQueueIconSlot
{
public:
	virtual bool IsEnabled();
	virtual void SetListener(BuildQueueIconListener *listener);
	virtual void vfunc_0x08();
	virtual void vfunc_0x0C(int value);
	virtual void vfunc_0x10();
	virtual void vfunc_0x14(int value);
	virtual void vfunc_0x18();
	virtual void vfunc_0x1C(int value);
	virtual void vfunc_0x20();
	virtual void SetState(int state);
};

}

namespace StrategicInGameUI {
namespace BuildQueueDetailsPanel {

class Impl
{
public:
	class Icon
	{
	public:
		virtual void OnBuildQueueIconSlotLeftClicked(StrategicHUD::BuildQueueIconSlot *slot);
		virtual void OnBuildQueueIconSlotRightClicked(StrategicHUD::BuildQueueIconSlot *slot);
		virtual void OnBuildQueueIconSlotRollOut(StrategicHUD::BuildQueueIconSlot *slot);
		virtual void OnBuildQueueIconSlotRollOver(StrategicHUD::BuildQueueIconSlot *slot);

		void Select();
		void Deselect();
		void HideRollOver();
		void ShowRollOver();

		Impl *m_owner;
		int m_index;
		StrategicHUD::BuildQueueIconSlot *m_slot;
		int m_field10;
		int m_field14;
		int m_field18;
		int m_field1C;
		bool m_selected;
		bool m_rolledOver;
	};

	void SelectQueueIndex(int index);
	void ShowUnitStats(int index);
	Icon *GetIcon(int index);

	char m_pad00[0x18];
	QueueOwner *m_queueOwner;
	char m_pad1C[4];
	Icon *m_headIcon;
	Icon **m_icons;
	char m_pad28[8];
	int m_selectedIndex;
};

}
}

#endif
