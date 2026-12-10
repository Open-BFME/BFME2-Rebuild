// W3DTankDraw.h: the tracked-vehicle model draw (W3DScriptedModelDraw subclass).
// Target facts: the constructor 0x000CE960 stores the primary table 0x007CCBE8 (68 slots) and the
// base's two secondary tables. Against the base's table 0x007CA090 it overrides slots 0-4,
// 11 (doDrawModule 0x000CE3E3), 16 (setHidden 0x000CE129), 35 (setFullyObscuredByShroud 0x000CE147)
// and 63 (onRenderObjRecreated, the jump 0x000CE3DE). The members start at 0x2E8, where the base's 0x2E8 bytes end:
// the constructor 0x000CEA6C builds the two particle system handles (0x2E8, 0x2F4), clears the previous render
// object (0x300) and every tread's render object (0x304, 0x14 apart), zeroes the tread count (0x354) and stores
// (1, 0, 0) at 0x358; the destructor 0x000CE960 releases the treads and the handles; operator new takes 0x364.
#pragma once
#ifndef BFME2_W3DTANKDRAW_H
#define BFME2_W3DTANKDRAW_H

#include "GameClient/W3DScriptedModelDraw.h"
#include "GameClient/ParticleSys.h"
#include "WWMath/Vector2.h"
#include "GameLogic/Module/W3DTankDrawModuleData.h"

class RenderObjClass;

class W3DTankDraw : public W3DScriptedModelDraw
{
public:
	W3DTankDraw(Thing *thing, const ModuleData *moduleData);				// 0x000CE960
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	static ModuleData *friend_newModuleData(INI *ini);
	virtual NameKeyType getModuleNameKey() const;							// 4: 0x000CE9EE
	virtual void doDrawModule(const Matrix3D *transformMtx);				// 11: 0x000CE3E3
	virtual void setHidden(Bool hidden);									// 16: 0x000CE129
	void rva000CE09E();
	void rva000CE0EA();
	virtual void setFullyObscuredByShroud(Bool fullyObscured);				// 35: 0x000CE147
	virtual void onRenderObjRecreated();									// 63: 0x000CE3DE, a jump to updateTreadObjects

	// Zero Hour's tread table: updateTreadObjects keeps up to four tread sub objects, 0x14 bytes apart.
	enum { MAX_TREADS_PER_TANK = 4 };
	enum TreadType { TREAD_LEFT, TREAD_RIGHT, TREAD_MIDDLE };

	struct TreadObjectInfo
	{
		// The per-mesh user data Set_User_Data hands the renderer: Zero Hour's signature word and UV offset.
		struct MaterialSettings
		{
			UnsignedInt m_signature;								// 0x00
			Vector2 customUVOffset;									// 0x04
		};
		RenderObjClass *m_robj;										// 0x00
		TreadType m_type;											// 0x04
		MaterialSettings m_materialSettings;						// 0x08
	};

protected:
	virtual ~W3DTankDraw();													// 0: scalar deleting 0x000CEB2C
	virtual void loadPostProcess();											// 1: 0x000CEA39
	virtual const char *GetSnapshotName() const;							// 2: 0x000CEA33
	virtual void xfer(Xfer *xfer);											// 3: 0x000CE03C
	void updateTreadObjects();
	void tossEmitters();
	void createEmitters();
	void updateTreadPositions(Real uvDelta);								// 0x000CDFC8
	const W3DTankDrawModuleData *getW3DTankDrawModuleData() const { const ModuleData *data = getModuleData(); return static_cast<const W3DTankDrawModuleData *>(data); }

	ParticleSystemHandle m_treadDebrisLeft;									// 0x2E8
	ParticleSystemHandle m_treadDebrisRight;								// 0x2F4
	RenderObjClass *m_prevRenderObj;										// 0x300: the render object the tread table was built for
	TreadObjectInfo m_treads[MAX_TREADS_PER_TANK];							// 0x304
	Int m_treadCount;														// 0x354
	Coord3D m_lastDirection;												// 0x358
};

typedef char W3DTankDraw_size[(sizeof(W3DTankDraw) == 0x364) ? 1 : -1];

#endif
