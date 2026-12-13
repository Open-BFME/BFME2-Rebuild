#pragma once

#include "Common/GameType.h"

class RenderObjClass;

// The module data fields that drive the emissive glow.
struct EmissiveGlowData
{
	char m_unknown[0x14];
	Real m_baseLevel;	// +0x14
	Real m_amplitude;	// +0x18
};

class EmissiveGlowDataRef
{
public:
	const EmissiveGlowData *operator->() const;

private:
	const EmissiveGlowData *m_overridable;
};

// The drawing that receives the emissive color.
struct EmissiveGlowTarget
{
	char m_unknown[8];
	RenderObjClass *m_renderObj;	// +0x08
};

class Rva003FA835
{
public:
	void rva003FA705(EmissiveGlowTarget *target, Real level);
	void rva003FA781(Bool enable);
	void rva003FA7D3(Bool enable);

private:
	char m_unknown[8];
	EmissiveGlowDataRef m_data;		// +0x08
	char m_unknownC[4];
	EmissiveGlowTarget *m_target;	// +0x10
	Bool m_fading;					// +0x14
	Real m_time;					// +0x18
	Real m_level;					// +0x1C
	Real m_pulse;					// +0x20
};
