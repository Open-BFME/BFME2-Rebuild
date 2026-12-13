#pragma once

#include "Common/AsciiString.h"

namespace StrategicHUD
{
// One row of the checklist panel, driven through the Apt movie clip whose
// level and name it stores.
class ChecklistUIItemMovieClip
{
public:
	virtual ~ChecklistUIItemMovieClip();

	void Flash();

private:
	int m_level;        // +0x04
	AsciiString m_name; // +0x08
};
}
