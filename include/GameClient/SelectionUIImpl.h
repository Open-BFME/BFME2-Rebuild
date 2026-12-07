// Strategic HUD selection panel: shows the selection's command points and
// plays a highlight animation while it is shown and flagged.
#pragma once

#include "Common/AsciiString.h"
#include "GameClient/AptCallbackAdders.h"

namespace StrategicHUD
{
class SelectionUIImpl
{
public:
	SelectionUIImpl(int level, const AsciiString &name);
	virtual ~SelectionUIImpl();

	void ShowCommandPoints(int used, int available);
	void HideCommandPoints();
	void Show();
	void Hide();
	void StartHighlight(int);
	void StopHighlight(int);

private:
	void PlayHighlight();
	void StopHighlightAnimation();
	void ShowContents();
	void HideContents();

	int m_level;						// +0x04
	AsciiString m_name;					// +0x08
	AptCommandMapAdder m_commands;		// +0x0C
	// +0x18: the highlight animator, the running highlight and its source
	// (two AptRefs); the highlight rows are not recovered yet.
	unsigned char m_highlightState[0x10];
	int m_usedCommandPoints;			// +0x28, -1 until shown
	int m_availableCommandPoints;		// +0x2C, -1 until shown
	bool m_shown;						// +0x30
	bool m_commandPointsShown;			// +0x31
	bool m_highlighted;					// +0x32
};

// Sets the command-points text of the selection panel at LEVEL named NAME.
void SetSelectionCommandPointsString(int level, AsciiString *name, int used, int available);

typedef char SelectionUIImpl_size[(sizeof(SelectionUIImpl) == 0x34) ? 1 : -1];
}
