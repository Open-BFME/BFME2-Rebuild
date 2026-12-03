// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#include "Common/AsciiString.h"

// One Miles 3D provider as enumerated at startup: its name, its handle and
// whether it opened successfully.
struct ProviderInfo
{
	AsciiString name;
	unsigned int id;
	bool m_isValid;
};

enum { MAX_HW_PROVIDERS = 64, PROVIDER_ERROR = 0xFFFFFFFF };

// Only the members the functions written here touch; the leading block holds
// the vtable and the AudioManager base, the gaps fields not yet recovered.
class MilesAudioManager
{
public:
	void notifyOf2DSampleCompletion();
	void notifyOf3DSampleCompletion();
	unsigned int getProviderIndex(const AsciiString &providerName) const;

private:
	char m_baseAndEarlyFields[0x684];
	unsigned int m_num2DSamplesPlaying; // 0x684
	unsigned int m_num3DSamplesPlaying; // 0x688
	char m_midFields[0x6cc - 0x68c];
	ProviderInfo m_provider3D[MAX_HW_PROVIDERS]; // 0x6CC
	unsigned int m_providerCount; // 0x9CC
	unsigned int m_selectedProvider; // 0x9D0
};
