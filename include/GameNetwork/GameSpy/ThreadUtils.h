// ThreadUtils.h: the text conversions the GameSpy threads share (Zero Hour's ThreadUtils.h).
// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#ifndef BFME2_THREADUTILS_H
#define BFME2_THREADUTILS_H

#include <string>
#include "Common/GameType.h"

_STL::string WideCharStringToMultiByte(const WideChar *orig);

#endif
