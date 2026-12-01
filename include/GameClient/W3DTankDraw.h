// W3DTankDraw.h: the tracked-vehicle model draw (W3DScriptedModelDraw subclass).
// Target facts: the constructor 0x000CE960 stores the primary table 0x007CCBE8 (68 slots) and the
// base's two secondary tables. Against the base's table 0x007CA090 it overrides slots 0-4,
// 11 (doDrawModule 0x000CE3E3), 16 (setHidden 0x000CE129), 35 (setFullyObscuredByShroud 0x000CE147)
// and 63 (onRenderObjRecreated, the jump 0x000CE3DE). The members are witnessed by tossEmitters
// 0x000CE7B4 (the two particle-system handles), updateTreadObjects 0x000CE16A (the drawn render
// object, the tread array and its count) and the constructor 0x000CEA6C; names are Zero Hour's.
#pragma once
#ifndef BFME2_W3DTANKDRAW_H
#define BFME2_W3DTANKDRAW_H

#include <stddef.h>
#include "Common/Coord3D.h"
#include "GameClient/ParticleSys.h"
#include "GameClient/W3DScriptedModelDraw.h"
#include "GameLogic/Module/W3DTankDrawModuleData.h"
#include "WWMath/Vector2.h"

class W3DTankDraw : public W3DScriptedModelDraw
{
public:
	W3DTankDraw(Thing *thing, const ModuleData *moduleData);				// 0x000CE960
	static ModuleData *friend_newModuleData(INI *ini);
	virtual NameKeyType getModuleNameKey() const;							// 4: 0x000CE9EE
	virtual void doDrawModule(const Matrix3D *transformMtx);				// 11: 0x000CE3E3
	virtual void setHidden(Bool hidden);									// 16: 0x000CE129
	virtual void setFullyObscuredByShroud(Bool fullyObscured);				// 35: 0x000CE147
	virtual void onRenderObjRecreated();									// 63: 0x000CE3DE, a jump to updateTreadObjects

protected:
	virtual ~W3DTankDraw();													// 0: scalar deleting 0x000CEB2C
	virtual void loadPostProcess();											// 1: 0x000CEA39
	virtual const char *GetSnapshotName() const;							// 2: 0x000CEA33
	virtual void xfer(Xfer *xfer);											// 3: 0x000CE03C
	void updateTreadObjects();
	void tossEmitters();
	void createEmitters();
	void updateTreadPositions(Real uvDelta);								// 0x000CDFC8

	const W3DTankDrawModuleData *getW3DTankDrawModuleData() const
	{
		return static_cast<const W3DTankDrawModuleData *>(m_moduleData);
	}

	enum { MAX_TREADS_PER_TANK = 4 };
	enum TreadType { TREAD_LEFT, TREAD_RIGHT, TREAD_MIDDLE };

	// What a tread sub-object's user data points at.
	struct TreadMaterialSettings
	{
		Int Struct_ID;
		Vector2 customUVOffset;
	};

	struct TreadObjectInfo
	{
		RenderObjClass *m_robj;
		TreadType m_type;
		TreadMaterialSettings m_materialSettings;
	};

	ParticleSystemHandle m_treadDebrisLeft;									// +0x2E8
	ParticleSystemHandle m_treadDebrisRight;								// +0x2F4
	RenderObjClass *m_prevRenderObj;										// +0x300
	TreadObjectInfo m_treads[MAX_TREADS_PER_TANK];							// +0x304
	Int m_treadCount;														// +0x354
	Coord3D m_lastDirection;												// +0x358
};
// SIZE 0x364
typedef char W3DTankDraw_size[(sizeof(W3DTankDraw) == 0x364) ? 1 : -1];

#endif
