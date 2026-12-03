// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0033EC93 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/OpacityEnvelope.h"

enum EnvelopePhase
{
	ENVELOPE_DELAY,
	ENVELOPE_ATTACK,
	ENVELOPE_DECAY,
	ENVELOPE_SUSTAIN,
	ENVELOPE_RELEASE,
	ENVELOPE_FINISHED
};

static __forceinline float phaseFrameCount(unsigned int frames)
{
	float count = (float)frames;
	return (1.0f > count) ? 1.0f : count;
}

// FUNCTION: BFME2 0x0033EC93 size=402 name=?update@Rva001048C0@@QAE_NPBMPAM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool Rva001048C0::update(const float *, float *opacity)
{
	switch (m_state)
	{
	case ENVELOPE_DELAY:
		if ((unsigned int)m_unk0x0C++ >= m_initialDelay)
		{
			m_unk0x0C = 0;
			m_state = ENVELOPE_ATTACK;
			*opacity = m_initialOpacity;
		}
		*opacity = 0.0f;
		return true;

	case ENVELOPE_ATTACK:
		*opacity += (m_peakOpacity - m_initialOpacity) / phaseFrameCount(m_attackTime);
		if (*opacity >= m_peakOpacity)
		{
			*opacity = m_peakOpacity;
			m_state = ENVELOPE_DECAY;
		}
		return true;

	case ENVELOPE_DECAY:
		*opacity -= (m_peakOpacity - m_sustainOpacity) / phaseFrameCount(m_decayTime);
		if (*opacity <= m_sustainOpacity)
		{
			*opacity = m_sustainOpacity;
			m_state = ENVELOPE_SUSTAIN;
			m_unk0x0C = 0;
		}
		return true;

	case ENVELOPE_SUSTAIN:
		if ((unsigned int)m_unk0x0C++ >= m_sustainTime)
			m_state = ENVELOPE_RELEASE;
		*opacity = m_sustainOpacity;
		return true;

	case ENVELOPE_RELEASE:
		*opacity -= m_sustainOpacity / phaseFrameCount(m_releaseTime);
		if (*opacity <= 0.0f)
		{
			*opacity = 0.0f;
			m_state = ENVELOPE_FINISHED;
			m_unk0x0C = 0;
		}
		return true;
	}

	*opacity = 0.0f;
	return false;
}
