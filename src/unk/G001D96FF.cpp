// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001D96FF name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/AudioEventInfo.h"

// FUNCTION: BFME2 0x001D96FF size=10 name=?rva001D96FF@DynamicAudioEventInfo@@QAEXH@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
void AudioEventInfo::setControl(int mask)
{
	m_flags |= mask;
}
// FUNCTION: BFME2 0x001D9709 size=12 name=?rva001D9709@@YGXH@Z evidence=S:strong (no-this) tier=B hypothesis:mm1-gap-unit
void AudioEventInfo::clearControl(int mask)
{
	m_flags &= ~mask;
}
// FUNCTION: BFME2 0x001D9715 size=10 name=?rva001D9715@DynamicAudioEventInfo@@QAEXI@Z evidence=S:strong (position+fit) tier=B hypothesis:mm1-gap-unit
void AudioEventInfo::setType(unsigned int mask)
{
	m_type |= mask;
}
// FUNCTION: BFME2 0x001D971F size=12 name=?rva001D971F@DynamicAudioEventInfo@@QAEXI@Z evidence=S:strong (position+fit) tier=B hypothesis:mm1-gap-unit
void AudioEventInfo::clearType(unsigned int mask)
{
	m_type &= ~mask;
}
// FUNCTION: BFME2 0x001D972B size=17 name=?rva001D972B@DynamicAudioEventInfo@@QAEXM@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
void AudioEventInfo::setMinRange(float range)
{
	m_minRange = range;
}
// FUNCTION: BFME2 0x001D976E size=19 name=?initialize@Rva001D976EFields@@QAEPAU1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
AudioEventChannelVolume *AudioEventChannelVolume::initialize()
{
	channel = -1;
	volume = 1.0f;
	return this;
}
// FUNCTION: BFME2 0x001D9781 size=88 name=?rva001D9781@Rva001D98BD@@QAE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001D97D9 size=82 name=?rva001D97D9@Rva001D98BD@@QAE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool AudioEventInfo::isTypedSound() const
{
	if (m_soundType == 5)
	{
		const AudioSubsoundWeight *end = m_subsounds.end();
		for (const AudioSubsoundWeight *entry = m_subsounds.begin(); entry != end; ++entry)
		{
			const AudioEventInfo *child = entry->info.get();
			if (child && child->isTypedSound())
				return true;
		}
		return false;
	}
	return m_soundType == 3 || (m_soundType == 2 && (m_type & 2));
}
