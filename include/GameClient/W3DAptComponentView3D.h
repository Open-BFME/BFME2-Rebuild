// The Apt UI component that renders a 3D model view into a rectangle of the
// screen: a private scene and camera, plus the model's animation state.
//
// Target facts: vftable 0x00CF1600 has six slots, the deleting destructor then
// rva007402C0, Render, AddRenderObj, SetLight and SetFrame; the base's table
// has purecall in slots 1..5. The base constructor 0x007401E5 stores -1 at +0x4
// and clears +0x8, which its destructor releases as a string. The constructor
// 0x0074055A clears the scene, camera, model and animation words and stores its
// flag at +0x14; the factory 0x00740A45 allocates 0x30 bytes. Slots 2 and 3
// are unnamed here because the ledger spells those two bodies non-virtual.
#pragma once
#ifndef BFME2_W3DAPTCOMPONENTVIEW3D_H
#define BFME2_W3DAPTCOMPONENTVIEW3D_H

#include "Common/AsciiString.h"

class CameraClass;
class HAnimClass;
class RenderObjClass;
class SimpleSceneClass;

// The component base.
class AptView3D
{
public:
	virtual ~AptView3D();
	virtual void rva007402C0() = 0;
	virtual void vslot02() = 0;
	virtual void vslot03() = 0;
	virtual void SetLight(int index, float red, float green, float blue) = 0;
	virtual void SetFrame(int frame, const AsciiString &mode) = 0;

	int m_index;			// +0x04
	AsciiString m_name;		// +0x08
};

// A model's current animation (placeholder name from the ledger).
class Rva007401A3
{
public:
	~Rva007401A3();
	void SetFrame(int frame, int mode);

protected:
	RenderObjClass *m_renderObj;	// +0x0
	HAnimClass *m_anim;		// +0x4
	int m_mode;			// +0x8
	int m_frame;			// +0xC
};

class W3DAptComponentView3D : public AptView3D
{
public:
	W3DAptComponentView3D(unsigned char fixAspectRatio) throw();
	virtual ~W3DAptComponentView3D();

	virtual void rva007402C0();
	virtual void vslot02();
	virtual void vslot03();
	virtual void SetLight(int index, float red, float green, float blue);
	virtual void SetFrame(int frame, const AsciiString &mode);

protected:
	SimpleSceneClass *m_scene;		// +0x0C
	CameraClass *m_camera;			// +0x10
	unsigned char m_fixAspectRatio;	// +0x14
	RenderObjClass *m_model;		// +0x18
	int m_cameraBone;			// +0x1C
	Rva007401A3 m_animInfo;			// +0x20
};

typedef char W3DAptComponentView3DSize[(sizeof(W3DAptComponentView3D) == 0x30) ? 1 : -1];

#endif
