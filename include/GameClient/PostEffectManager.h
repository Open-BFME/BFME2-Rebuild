// PostEffectManager.h: owns the current post effect, the one queued to replace
// it, and the parameter list of each.
#pragma once
#ifndef BFME2_POSTEFFECTMANAGER_H
#define BFME2_POSTEFFECTMANAGER_H

#include <vector>
#include "GameClient/PostEffect.h"

typedef std::vector<PostEffectParameter> PostEffectParameterList;

class PostEffectManager
{
public:
	PostEffectManager() : m_current(NULL), m_pending(NULL) {}

	AsciiString getCurrentEffectName();
	void releaseCurrentEffect();
	void reset();
	void update();
	UnsignedByte setEffect(const AsciiString &name);
	PostEffect *createEffect(const AsciiString &name);

	void setParameters(const PostEffectParameterList &params)
	{
		m_parameters = params;
		if (m_current) {
			m_current->deactivate();
			m_current->activate();
		}
	}

private:
	PostEffect *m_current;
	PostEffectParameterList m_parameters;
	PostEffect *m_pending;
	PostEffectParameterList m_pendingParameters;
};
// SIZE 0x20

PostEffectManager *getPostEffectManager();
void shutdownPostEffectManager();

#endif
