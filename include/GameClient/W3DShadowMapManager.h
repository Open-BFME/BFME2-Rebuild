// W3DShadowMapManager.h: the shadow map renderer behind the Shadow.fx terrain shader (the manager the display keeps at VA 0x00DE1FF8).
// Layout facts (retail game.dat): the camera is at +0x00, the shadow render target texture at +0x14 and the optional post process
// target at +0x18; +0x1C is the depth surface, +0x20 the border shader's rendering method and +0x24 the post process method, and
// +0x28 is set when the device resources have to be re-acquired. RenderBorder 0x0007BBA2 draws the one pixel frame that keeps the
// map edge unshadowed; RenderPostProcess 0x0007BDAD runs the post process shader over the render target.
#pragma once
#ifndef BFME2_W3DSHADOWMAPMANAGER_H
#define BFME2_W3DSHADOWMAPMANAGER_H

#include "WW3D2/RenderingMethod.h"
#include "WW3D2/TextureBaseClass.h"

class CameraClass;
struct IDirect3DSurface9;

class W3DShadowMapManager
{
public:
	void RenderBorder();			// 0x0007BBA2
	void RenderPostProcess();		// 0x0007BDAD

private:
	CameraClass *m_camera;								// +0x00
	unsigned char m_unk0x04[0x10];
	TextureClass m_renderTarget;						// +0x14
	TextureClass m_postProcessTarget;					// +0x18
	IDirect3DSurface9 *m_depthBuffer;					// +0x1C
	FXShader::RenderingMethod *m_borderShader;			// +0x20 only read by RenderBorder; the reference is owned by the resource code
	FXShader::RenderingMethodRef m_postProcessShader;	// +0x24
	bool m_needsReset;									// +0x28
};

#endif
