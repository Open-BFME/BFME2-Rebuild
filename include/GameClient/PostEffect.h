// PostEffect.h: a full-screen post effect and the parameters handed to it.
#pragma once
#ifndef BFME2_POSTEFFECT_H
#define BFME2_POSTEFFECT_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"

// activate and deactivate are out of line and only forward to the hooks when
// the active flag changes.
class PostEffect
{
public:
	virtual AsciiString getName() const = 0;
	virtual ~PostEffect();
	virtual void onActivate() = 0;
	virtual void onDeactivate() = 0;
	virtual void doApply() = 0;

	void activate();
	void deactivate();

protected:
	Bool m_active;
};

// One named parameter handed to a post effect.
struct PostEffectParameter
{
	AsciiString m_name;
	Int m_type;
	Real m_value[4];
	AsciiString m_texture;
};
// SIZE 0x1C

// Name of the lookup-table effect, the one kind the manager creates and so deletes.
extern AsciiString TheLookupTablePostEffectName;

#endif
