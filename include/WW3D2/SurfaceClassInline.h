// SurfaceClassInline.h: the inline assignment of SurfaceClass, which holds a COM reference to its Direct3D surface.
// It needs the complete IDirect3DSurface9, so it lives apart from SurfaceClass.h (most includers of that header do not
// see d3d9.h) and a file includes it where the copy is expanded in place.
//
// Target facts (retail): the copy takes the new reference first (slot 1), drops the old one (slot 2), then stores the
// pointer; DXWrapper::Set_Render_Target_With_Z expands the same sequence.
#pragma once
#ifndef BFME2_SURFACECLASSINLINE_H
#define BFME2_SURFACECLASSINLINE_H

#include "WW3D2/SurfaceClass.h"
#include <d3d9.h>

inline SurfaceClass::SurfaceClass(const SurfaceClass &other) : m_surface(other.m_surface)
{
	if (m_surface)
		m_surface->AddRef();
}

inline SurfaceClass &SurfaceClass::operator=(const SurfaceClass &other)
{
	if (other.m_surface)
		other.m_surface->AddRef();
	if (m_surface)
		m_surface->Release();
	m_surface = other.m_surface;
	return *this;
}

inline void SurfaceClass::Release()
{
	if (m_surface)
	{
		m_surface->Release();
		m_surface = 0;
	}
}

#endif
