// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// DXWrapperInline.h: DXWrapper::Set_Index_Buffer_Index_Offset for callers that expand it in place (Zero Hour defines it
// inline in dx8wrapper.h). It lives apart from dxwrapper.h because O00083B81.cpp includes that header and defines the
// out-of-line copy 0x00083B81.
//
// Target facts: DX8PolygonRendererClass::Render 0x00143630 expands the same compare and store as that copy.
#pragma once
#ifndef BFME2_DXWRAPPERINLINE_H
#define BFME2_DXWRAPPERINLINE_H

#include "WW3D2/dxwrapper.h"

inline void DXWrapper::Set_Index_Buffer_Index_Offset(unsigned offset)
{
	if (render_state.index_base_offset != offset) {
		render_state.index_base_offset = offset;
		render_state_changed |= INDEX_BUFFER_CHANGED;
	}
}

#endif
