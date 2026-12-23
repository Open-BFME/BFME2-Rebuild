// W3DScriptedModelDraw.h: BFME 2's model draw module, the base of the W3D model draw family.
// Target facts (code RVAs; tables are .rdata RVAs, VA = RVA + 0x400000):
//  - Retail has no separate W3DModelDraw class: the image registers only the module name
//    "W3DScriptedModelDraw", and its constructor 0x000C0DD8 calls DrawModule's 0x000B19A1 directly,
//    then stores three tables: 0x007CA090 (68 slots) at +0x00, 0x007CC588 (ObjectDrawInterface,
//    49 slots) at +0x0C and 0x007CA08C (1 slot) at +0x10. The map's W3DModelDraw:: names on this
//    class's bodies are donor spellings of Zero Hour's W3DModelDraw, which this class corresponds to.
//  - The derived draw modules (W3DHordeModelDraw 0x00078A82, W3DTruckDraw 0x000CB3FB,
//    W3DSailModelDraw 0x000D078F, ...) call 0x000C0DD8 and store the same two secondary tables, so
//    they derive from this class and override only primary-table slots.
//  - Primary slots 0-61 are DrawModule's; the overrides below are the slots whose target differs
//    from DrawModule's table 0x007C9690. Slots 62-67 are this class's own virtuals.
//  - The +0x10 base is a one-slot interface (slot 0 0x000BFB76 takes a const ModelConditionFlags &);
//    slots 9 and 10 (0x000CF155) hand it out. Its class name is not recovered, so it is not
//    declared yet.
//  - Data members are named where a written body reads or writes them; the spans between stay bytes.
#pragma once
#ifndef BFME2_W3DSCRIPTEDMODELDRAW_H
#define BFME2_W3DSCRIPTEDMODELDRAW_H

#include "GameClient/DrawModule.h"
#include "Common/AsciiString.h"
#include "Common/NameKeyGenerator.h"
#include "Common/RadiusDecal.h"
#include "WWMath/Matrix3D.h"
#include <stddef.h>
#include <vector>

struct BfmePod248;
class Shadow;
class HLodClass;
class HAnimClass;
class TerrainTracksRenderObjClass;
class RenderObjClass;
class INI;
class Coord3D;

// The draw's per-condition records (Zero Hour's ModelConditionInfo, which BFME 2 splits in two).
//  - ModelSMConditionInfo is the INI-side record: model names and the turret list. Its
//    validateTurretInfo looks the turret bones up in the loaded model's record.
//  - ModelConditionInfo is that loaded model's record; it answers findPristineBone.
// Only the members the written bodies use are declared; the layouts are not recovered.

struct ModelConditionInfo
{
	static void parseRealRange(INI *ini, void *instance, void *store, const void *userData);
	// The bone's pristine transform, or NULL when the model has no such bone; the bone
	// index goes to boneIndex when it is given (0 when the bone is missing).
	const Matrix3D *findPristineBone(NameKeyType boneName, Int *boneIndex) const;
	// The bone's pristine position; the origin and false when the model has no such bone.
	Bool findPristineBonePos(NameKeyType boneName, Coord3D *pos) const;

	UnsignedByte m_leadingFields[0x24];
	Real m_animMinSpeedFactor;
	Real m_animMaxSpeedFactor;
};

struct ModelSMConditionInfo
{
	struct TurretInfo
	{
		NameKeyType m_turretAngleNameKey;
		NameKeyType m_turretPitchNameKey;
		Real m_turretArtAngle;
		Real m_turretArtPitch;
		Int m_turretAngleBone;
		Int m_turretPitchBone;
	};
	enum { MAX_TURRETS = 1 };

	const AsciiString &getModelName() const;
	void validateTurretInfo(const ModelConditionInfo *bones);

	UnsignedByte m_unk0x00[0x4C];
	std::vector<AsciiString> m_modelName;							// 0x4C, the first entry is the model's name
	UnsignedByte m_unk0x58[0x5C - 0x58];
	AsciiString m_buttonImageName;
	AsciiString m_portraitImageName;
	UnsignedByte m_padBeforeTurrets[0xD0 - 0x64];
	std::vector<TurretInfo> m_turrets;								// 0xD0
	UnsignedByte m_unk0xDC[0xF5 - 0xDC];
	Bool m_turretsValid;											// 0xF5
};

typedef char ModelSMConditionInfo_off_m_modelName[(offsetof(ModelSMConditionInfo, m_modelName) == 0x4C) ? 1 : -1];
typedef char ModelSMConditionInfo_off_m_turrets[(offsetof(ModelSMConditionInfo, m_turrets) == 0xD0) ? 1 : -1];
typedef char ModelSMConditionInfo_off_m_turretsValid[(offsetof(ModelSMConditionInfo, m_turretsValid) == 0xF5) ? 1 : -1];
typedef char ModelSMConditionInfo_TurretInfo_size[(sizeof(ModelSMConditionInfo::TurretInfo) == 0x18) ? 1 : -1];

// One of the three animations the model draw plays on its render object (0x1C bytes, an array at +0x110); the
// ledger's placeholder for the slot-completion test names the struct. The draw holds a reference on the animation,
// and slot 0 blends from slot 1 while a blend runs.
struct AnimSlot
{
	HAnimClass *m_anim;			// 0x00
	Real m_frame;				// 0x04: the frame Set_Animation is given
	Real m_prevFrame;			// 0x08: the frame before the last step
	Real m_blendTime;			// 0x0C: the blend time buildPlayingAnimationStringInfo prints
	Int m_mode;					// 0x10: the HLod animation mode (an index into the mode names)
	Int m_unk0x14;				// 0x14: 1 once the slot is cleared
	Bool m_unk0x18;				// 0x18
	Bool m_unk0x19;				// 0x19: a third animation waits in slot 2 while slot 1 has it set
};

// One entry of the sub object show/hide and fade lists (updateSubObjects walks them 0x18 bytes apart): the sub
// object name, which may end in a wildcard, and the hide flag (Zero Hour's HideShowSubObjInfo).
struct SubObjectVisibility
{
	AsciiString m_name;		// 0x00
	Bool m_hide;			// 0x04
	Byte m_unk0x05[0x13];	// 0x05
};

struct BfmeThingVKEBlock
{
	Int m_words[16];
};

// A particle record of the scripted model draw (0x58 bytes), held by one of the draw's script event records: a
// name, a flag, four words and a 64-byte block that holds the particle system template name. The draw copies it
// before it resolves the template.
struct BfmeThingVKE
{
	BfmeThingVKE(const BfmeThingVKE &other);

	AsciiString m_name;			// +0x00
	Bool m_unk0x04;
	Int m_unk0x08;
	Int m_unk0x0C;
	Int m_unk0x10;
	Int m_unk0x14;
	BfmeThingVKEBlock m_block;	// +0x18
};
typedef char BfmeThingVKESize[(sizeof(BfmeThingVKE) == 0x58) ? 1 : -1];

// The one-slot interface at +0x10 of the model draw modules, under the ledger's names for its slot 0. Slot 0 takes a model condition set.
class Rva000BFB76Interface
{
public:
	virtual void rva000BFB76(const ModelConditionFlags &condition, Bool arg1, Int arg2) = 0;
};

class W3DScriptedModelDraw : public DrawModule, public ObjectDrawInterface, public Rva000BFB76Interface
{
public:
	W3DScriptedModelDraw(Thing *thing, const ModuleData *moduleData);		// 0x000C0DD8
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	static ModuleData *friend_newModuleData(INI *ini);

	// DrawModule (primary table 0x007CA090)
	virtual NameKeyType getModuleNameKey() const;							// 4
	virtual void onDrawableBoundToObject();									// 6
	virtual void preloadAssets();											// 7
	virtual void *vslot09();												// 9: this + 0x10, the one-slot interface (0x000CF155)
	virtual void *vslot10();												// 10: the same body
	virtual void doDrawModule(const Matrix3D *transformMtx);				// 11
	virtual void setShadowsEnabled(Bool enable);							// 12
	virtual void releaseShadows();											// 13
	virtual void allocateShadows();											// 14
	virtual void vslot15();													// 15
	virtual void setHidden(Bool hidden);									// 16
	virtual Bool vslot17();													// 17
	virtual void vslot18(Bool a);											// 18
	virtual void vslot19(const AsciiString &a);								// 19
	virtual void setTerrainDecal(TerrainDecalType type);					// 20
	virtual void setTerrainDecalSize(Real x, Real y);						// 21
	virtual void setTerrainDecalOpacity(Real opacity);						// 22
	virtual void vslot23(Int a);											// 23
	virtual void vslot24(Int a);											// 24
	virtual void vslot25(const Coord3D *a, const Coord3D *b);				// 25
	virtual void vslot26(void *a);											// 26
	virtual void vslot27(Int a, Int b);										// 27
	virtual void vslot28();													// 28
	virtual void vslot29(Int a);											// 29
	virtual void setDeathDecalPosition(Int a);								// 30
	virtual void vslot31(Real a);											// 31
	virtual void vslot32(Int a);											// 32
	virtual void createDeathDecal(Int a, Real b, Int c);					// 33
	virtual void vslot34();													// 34
	virtual void setFullyObscuredByShroud(Bool fullyObscured);				// 35
	virtual void vslot36();													// 36
	virtual Bool isVisible() const;											// 37
	virtual void reactToTransformChange(const Matrix3D *oldMtx, const Coord3D *oldPos, Real oldAngle);	// 38
	virtual void reactToGeometryChange() {}									// 39: the shared `ret` 0x000B3FD0 (Zero Hour's is empty too)
	virtual ObjectDrawInterface *getObjectDrawInterface() { return this; }				// 42: 0x000CA841, this + 0x0C
	virtual const ObjectDrawInterface *getObjectDrawInterface() const { return this; }	// 41: the same body
	virtual RenderObjClass *getRenderObject();								// 49: a member load that folds with another class's getter at 0x00225A98
	virtual Real vslot50();													// 50
	virtual const Image *getPortraitImage();								// 51
	virtual const Image *getButtonImage();									// 52
	virtual void vslot53(Int a);											// 53
	virtual void SetRampMeshOverload(const char *name, Int index);			// 54
	virtual Bool vslot55();													// 55
	virtual void vslot56(AsciiString *a, Int b);							// 56
	virtual void vslot57();													// 57
	virtual void vslot58(Bool a);											// 58
	virtual void vslot59(void *a);											// 59
	virtual Bool vslot60();												// 60: forwards to the slot 30 of the object at +4
	virtual void rva000BFB76(const ModelConditionFlags &condition, Bool arg1, Int arg2);	// the +0x10 interface slot 0
	virtual void vslot61();													// 61

	// ObjectDrawInterface (table 0x007CC588): every slot is this class's
	virtual Bool clientOnly_getRenderObjInfo(Coord3D *pos, Real *boundingSphereRadius, Matrix3D *transform) const;	// 0
	virtual Bool clientOnly_getRenderObjBoundBox(OBBoxClass *boundingBox) const;						// 1
	virtual Bool clientOnly_getRenderObjBoneTransform(const AsciiString &boneName, Matrix3D *set) const;	// 2
	virtual Int getPristineBonePositionsForConditionState(const ModelConditionFlags &condition, const char *boneNamePrefix,
		Int startIndex, Coord3D *positions, Matrix3D *transforms, Int maxBones, Int *unused) const;	// 3
	virtual Int getCurrentBonePositions(const char *boneNamePrefix, Int startIndex, Coord3D *positions,
		Matrix3D *transforms, Int maxBones) const;													// 4
	virtual Bool getCurrentWorldspaceClientBonePositions(const char *boneName, Matrix3D &transform) const;	// 5
	virtual Bool getProjectileLaunchOffset(const ModelConditionFlags &condition, Int wslot, Int specificBarrelToUse,
		Matrix3D *launchPos, Int tur, Coord3D *turretRotPos, Coord3D *turretPitchPos) const;			// 6
	virtual void updateProjectileClipStatus(UnsignedInt shotsRemaining, UnsignedInt maxShots, Int slot);	// 7
	virtual void updateDrawModuleSupplyStatus(Int maxSupply, Int currentSupply) {}			// 8: the shared `ret 8` 0x0050B238
	virtual Int getPlayingAnimationCount();									// 9
	virtual AsciiString getPlayingAnimationName(Int index);					// 10
	virtual void *getPlayingAnimationNameKey(Int index);					// 11
	virtual void buildPlayingAnimationStringInfo(Int index, AsciiString *name, AsciiString *info);	// 12
	virtual void *vslot13();												// 13
	virtual Bool getAnimationFrameCount(const AsciiString &name, Int *count);	// 14
	virtual void getPlayingAnimationFrameRanges(Int index, Real *first, Real *last);	// 15
	virtual void vslot16(Int a);											// 16
	virtual void vslot17(Int a, Int b);										// 17
	virtual void notifyDrawModuleDependencyCleared();						// 18
	virtual void vslot19(Int a);											// 19
	virtual void vslot20(Real a);											// 20
	virtual void replaceIndicatorColor(UnsignedInt color);					// 21
	virtual Bool handleWeaponFireFX(Int wslot, Int specificBarrelToUse, const FXList *fxl, Real weaponSpeed,
		const Coord3D *victimPos);											// 22
	virtual Int getBarrelCount(Int wslot) const;							// 23
	virtual void setSelectable(Bool selectable);							// 24
	virtual void setAnimationLoopDuration(UnsignedInt numFrames);			// 25
	virtual void setAnimationCompletionTime(UnsignedInt numFrames);			// 26
	virtual Bool updateBonesForClientParticleSystems(Bool a);				// 27
	virtual void setPauseAnimation(Bool pauseAnim);							// 28
	virtual void updateSubObjects();										// 29
	virtual void vslot30(Int a);											// 30
	virtual void vslot31(Int a, Int b);										// 31
	virtual void drawInterfaceSlot32(Int a);								// 32
	virtual void vslot33(const void *textures);								// 33
	virtual void vslot34(const AsciiString &a, Bool b, Bool c, Real d, Real e);	// 34
	virtual void vslot35(AsciiString a, Bool b, UnsignedInt c);				// 35
	virtual Int vslot36(Int a);												// 36
	virtual Int vslot37(Int a);												// 37
	virtual Int vslot38(Int a);												// 38
	virtual Int vslot39(Int a);												// 39
	virtual Int vslot40();													// 40
	virtual Int vslot41();													// 41
	virtual Bool vslot42(BridgeInfo *info, PolygonTrigger **trigger, RenderObjClass **robj, Bool b);	// 42
	virtual Bool vslot43(BridgeInfo *info, PolygonTrigger **trigger, RenderObjClass **robj, Bool b);	// 43
	virtual Bool vslot44(Int a, void *b);									// 44
	virtual void vslot45();													// 45
	virtual void vslot46();													// 46
	virtual Bool vslot47(Int *a, void *b);					// 47: the shared `mov al,1; ret 8` 0x0050B5F1
	virtual void vslot48(Int a) const;										// 48

	// Slot 63 is public: the ledger spells W3DTankDraw's and W3DTruckDraw's overrides UAE.
	virtual void onRenderObjRecreated();									// 63: the shared `ret`; W3DTruckDraw and W3DTankDraw override it (map names, Zero Hour's)

protected:
	virtual ~W3DScriptedModelDraw();										// 0x000C79C9
	virtual void loadPostProcess();											// 1
	virtual const char *GetSnapshotName() const;							// 2
	virtual void xfer(Xfer *xfer);											// 3

	// This class's own virtuals, slots 62-67 of the primary table.
	virtual void slot62();													// 62: 0x000B3D39, no arguments
	virtual Bool setModelState(const ModelConditionInfo *newState, Bool arg2, void *arg3);	// 64: 0x000C4E23 (map's spelling; the last argument's type is not recovered)
	virtual void adjustTransformMtx(Matrix3D &mtx) const {}				// 65: the shared `ret 4`; W3DSailModelDraw's override 0x000D08C3 transforms the matrix (Zero Hour's name)
	virtual Int slot66();													// 66: 0x000C124C returns 100000
	virtual Int slot67(Int count);											// 67: 0x000B3E96, a client random value in [0, count - 1]

	void doStartOrStopParticleSys();										// 0x000B6EDE
	void handleClientTurretPositioning();

public:
	// The animation slots (the playing-animation queries compare an index against this count unsigned).
	static const UnsignedInt MAX_ANIMATION_SLOTS = 3;

	Real getCurrentAnimFraction() const;									// Zero Hour's name and body
	Bool setCurAnimDurationInMsec(Real desiredDurationInMsec);				// Zero Hour's name and body
	void rva000B2FBB(Real fraction, const Matrix3D *transform);				// starts a transform blend
	UnsignedByte rva000B3A68();												// animation slots 0 and 1 both hold one
	void applyBlendedAnimation(RenderObjClass *robj);						// slot 0 blended with slot 1
	void applyAnimationFrame(RenderObjClass *robj);							// slot 0 at its frame
	void setAnimationSlot(Int slot, HAnimClass *anim, Bool a, Int mode, Real blendTime, Real frame, Real prevFrame,
		Bool c, Int d);
	void rva000B3C61(Int slot);												// clears a slot
	void rva000B3CCF(Int to, Int from);										// moves a slot
	void rva000B3E82(UnsignedByte flag);									// the render object's flag behind slot 107
	void rva000B5D7F(HAnimClass *anim, Bool a, Int mode, Real blendTime, Real frame, Real prevFrame, Bool c,
		Real speed);														// starts an animation, blended when it can be
	void rva000B5FE6();														// preloadAssets' work on the render object
	void rva000C0386();														// processes the animations once per display sync time
	void applySubObjectVisibility(SubObjectVisibility *info, RenderObjClass *subObject, Int subObjectIndex);	// one show/hide entry

	// The module's own members. The spans between the known ones are not recovered;
	// the one-slot interface's vtable pointer at 0x10 belongs to Rva000BFB76Interface. The object is 0x2E8 bytes in retail. The
	// setPauseAnimation offsets are interface-relative in its body (the interface
	// subobject sits at +0x0C), which is why they read 0x44/0x75/0x78 there.
	const ModelSMConditionInfo *m_curState;	// Zero Hour's member; getButtonImage reads the state's image names
	const BfmePod248 *m_curAnimState;		// the animation state getCurrentAnimFraction requires
	UnsignedByte m_padBeforeShroud[0x49 - 0x1C];
	Bool m_fullyObscuredByShroud;			// 0x49, the last value setFullyObscuredByShroud stored
	Bool m_shadowEnabled;					// 0x4A, the last value setShadowsEnabled stored
	Bool m_unk0x4B;							// 0x4B, blocks the shadow while set
	Bool m_hidden;							// 0x4C, the last value setHidden stored
	Bool m_unk0x4D;							// 0x4D, keeps the model shown while set
	UnsignedByte m_unk0x4E[0x50 - 0x4E];
	RenderObjClass *m_renderObject;			// 0x50, the model's render object
	UnsignedByte m_unk0x54[0x58 - 0x54];
	Shadow *m_shadow;						// 0x58
	Shadow *m_terrainDecal;					// 0x5C, read by setTerrainDecalSize
	TerrainTracksRenderObjClass *m_trackRenderObject;	// 0x60, the tracks a hidden model caps off
	UnsignedByte m_unk0x64[0x81 - 0x64];
	Bool m_pauseAnimation;					// 0x81
	UnsignedByte m_unk0x82[0x84 - 0x82];
	Int m_animationMode;					// 0x84, the mode setPauseAnimation restores
	UnsignedByte m_unk0x88[0x90 - 0x88];
	Real m_blendFramesLeft;					// 0x90: frames left of the blend from slot 1 into slot 0
	Real m_blendFrames;						// 0x94: the blend's length in frames (1 when none runs)
	Real m_unk0x98;							// 0x98: the speed rva000B5D7F was last given
	Real m_animFrameRateMultiplier;			// 0x9C: Zero Hour's member, set by setCurAnimDurationInMsec
	Bool m_unk0xA0;							// 0xA0: set by notifyDrawModuleDependencyCleared and vslot20
	UnsignedByte m_unk0xA1[0xA4 - 0xA1];
	DrawableID m_parentDrawableID;			// 0xA4: vslot20 clears it with the bone name below
	UnsignedByte m_unk0xA8[0xB4 - 0xA8];
	AsciiString m_parentBoneName;			// 0xB4
	UnsignedByte m_unk0xB8[0xBC - 0xB8];
	Int m_curLOD;							// 0xBC: the LOD level slot62 last gave the render object
	Int m_requestedLOD;						// 0xC0: the LOD level slot62 last asked the drawable to change to
	UnsignedByte m_unk0xC4[0x110 - 0xC4];
	AnimSlot m_animSlots[MAX_ANIMATION_SLOTS];	// 0x110
	UnsignedByte m_unk0x164[0x214 - 0x164];
	Int m_selectable;						// 0x214: what setSelectable stored
	RadiusDecal m_deathDecal;				// 0x218: vslot31 turns its decal
	UnsignedByte m_unk0x228[0x260 - 0x228];
	AsciiString m_unk0x260;					// 0x260: vslot55 answers whether it is set
	AsciiString m_rampMeshOverload[2];		// 0x264, the two ramp mesh names SetRampMeshOverload fills
	UnsignedByte m_unk0x26C[0x28E - 0x26C];
	Bool m_unk0x28E;						// 0x28E, makes setHidden honour the module data's AffectedByStealth
	UnsignedByte m_unk0x28F[0x290 - 0x28F];
	Matrix3D m_blendMatrix;					// 0x290: the transform rva000B2FBB blends from
	Real m_blendFraction;					// 0x2C0
	UnsignedInt m_blendFrame;				// 0x2C4: the client frame rva000B2FBB stored
	Real m_prevTurretAngle;					// 0x2C8: the turret angles the client draw interpolates between
	Real m_prevTurretPitch;					// 0x2CC   (below -1000 until the first one is set)
	Real m_newTurretAngle;					// 0x2D0
	Real m_newTurretPitch;					// 0x2D4
	UnsignedByte m_unk0x2D8[0x2E0 - 0x2D8];
	const Image *m_buttonImage;				// 0x2E0: the current model state's ButtonImageName, looked up
	AsciiString m_buttonImageName;			// 0x2E4: the name m_buttonImage was looked up for
};

typedef char W3DScriptedModelDraw_size[(sizeof(W3DScriptedModelDraw) == 0x2E8) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_renderObject[(offsetof(W3DScriptedModelDraw, m_renderObject) == 0x50) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_fullyObscuredByShroud[(offsetof(W3DScriptedModelDraw, m_fullyObscuredByShroud) == 0x49) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_shadowEnabled[(offsetof(W3DScriptedModelDraw, m_shadowEnabled) == 0x4A) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_shadow[(offsetof(W3DScriptedModelDraw, m_shadow) == 0x58) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_pauseAnimation[(offsetof(W3DScriptedModelDraw, m_pauseAnimation) == 0x81) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_rampMeshOverload[(offsetof(W3DScriptedModelDraw, m_rampMeshOverload) == 0x264) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_hidden[(offsetof(W3DScriptedModelDraw, m_hidden) == 0x4C) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_trackRenderObject[(offsetof(W3DScriptedModelDraw, m_trackRenderObject) == 0x60) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_unk0x28E[(offsetof(W3DScriptedModelDraw, m_unk0x28E) == 0x28E) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_animationMode[(offsetof(W3DScriptedModelDraw, m_animationMode) == 0x84) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_curLOD[(offsetof(W3DScriptedModelDraw, m_curLOD) == 0xBC) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_animSlots[(offsetof(W3DScriptedModelDraw, m_animSlots) == 0x110) ? 1 : -1];
typedef char W3DScriptedModelDraw_off_m_blendMatrix[(offsetof(W3DScriptedModelDraw, m_blendMatrix) == 0x290) ? 1 : -1];

#endif
