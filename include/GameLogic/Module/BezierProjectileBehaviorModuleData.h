#pragma once
#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/ModuleData.h"
#include "Common/BitFlags.h"

class FXList;
class WeaponTemplate;

class BezierProjectileBehaviorModuleData : public ModuleData
{
public:
	BezierProjectileBehaviorModuleData();
	static void buildFieldParse(MultiIniFieldParse &);

	Real m_firstHeight;                       // +0x08 FirstHeight
	Real m_secondHeight;                      // +0x0C SecondHeight
	Real m_firstPercentIndent;                // +0x10 FirstPercentIndent
	Real m_secondPercentIndent;               // +0x14 SecondPercentIndent
	Bool m_crushStyle;                        // +0x18 CrushStyle
	Bool m_dieOnImpact;                       // +0x19 DieOnImpact
	Int m_bounceCount;                        // +0x1C BounceCount
	Real m_bounceDistance;                    // +0x20 BounceDistance
	Real m_bounceFirstHeight;                 // +0x24 BounceFirstHeight
	Real m_bounceSecondHeight;                // +0x28 BounceSecondHeight
	Real m_bounceFirstPercentIndent;          // +0x2C BounceFirstPercentIndent
	Real m_bounceSecondPercentIndent;         // +0x30 BounceSecondPercentIndent
	Real m_curveFlattenMinDist;               // +0x34 CurveFlattenMinDist
	UnsignedInt m_finalStuckTime;             // +0x38 FinalStuckTime
	UnsignedInt m_preLandingStateTime;        // +0x3C PreLandingStateTime
	UnsignedInt m_invisibleFrames;            // +0x40 InvisibleFrames
	UnsignedInt m_fadeInTime;                 // +0x44 FadeInTime
	Bool m_tumbleRandomly;                    // +0x48 TumbleRandomly
	Bool m_orientToFlightPath;                // +0x49 OrientToFlightPath
	Bool m_detonateCallsKill;                 // +0x4A DetonateCallsKill
	UnsignedInt m_garrisonHitKillCount;       // +0x4C GarrisonHitKillCount
	KindOfMaskType m_garrisonHitKillRequiredKindOf;  // +0x50 GarrisonHitKillRequiredKindOf
	KindOfMaskType m_garrisonHitKillForbiddenKindOf; // +0x6C GarrisonHitKillForbiddenKindOf
	const FXList *m_garrisonHitKillFX;        // +0x88 GarrisonHitKillFX
	Real m_flightPathAdjustDistPerSecond;     // +0x8C FlightPathAdjustDistPerSecond
	Bool m_ignoreTerrainHeight;               // +0x90 IgnoreTerrainHeight
	Real m_firstPercentHeight;                // +0x94 FirstPercentHeight
	Real m_secondPercentHeight;               // +0x98 SecondPercentHeight
	const FXList *m_groundHitFX;              // +0x9C GroundHitFX
	const FXList *m_groundBounceFX;           // +0xA0 GroundBounceFX
	const WeaponTemplate *m_groundHitWeapon;  // +0xA4 GroundHitWeapon
	const WeaponTemplate *m_groundBounceWeapon; // +0xA8 GroundBounceWeapon
	Int m_preLandingEmotion;                  // +0xAC PreLandingEmotion
	Real m_preLandingEmotionRadius;           // +0xB0 PreLandingEmotionRadius
	Bool m_preLandingEmotionAffectsAllies;    // +0xB4 PreLandingEmotionAffectsAllies
	UnsignedInt m_postLandingStateTime;       // +0xB8 PostLandingStateTime
	Int m_postLandingEmotion;                 // +0xBC PostLandingEmotion
	Real m_postLandingEmotionRadius;          // +0xC0 PostLandingEmotionRadius
};
// SIZE 0xC4
typedef char BezierProjectileBehaviorModuleData_size[(sizeof(BezierProjectileBehaviorModuleData) == 0xC4) ? 1 : -1];
