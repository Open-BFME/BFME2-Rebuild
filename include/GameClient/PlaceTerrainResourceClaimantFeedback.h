// The placement feedback shown for a terrain resource building: a decal over the ground it
// could claim and the percentage of that ground that is claimable.
// The constructor of the outer class allocates 32 bytes for its Impl.
#pragma once
#ifndef BFME2_PLACETERRAINRESOURCECLAIMANTFEEDBACK_H
#define BFME2_PLACETERRAINRESOURCECLAIMANTFEEDBACK_H

#include "Common/GameType.h"
#include "Common/GlobalLanguage.h"

class DisplayString;
class Drawable;
class Shadow;
class TerrainResourceBehaviorModuleData;

// The look of the feedback: the claim decal's texture, the percentage text's font and its colour.
struct FeedbackParams
{
	AsciiString m_decalTexture;
	FontDesc m_font;
	int m_textColor;
};
typedef char FeedbackParamsSizeCheck[sizeof(FeedbackParams) == 0x14 ? 1 : -1];

class PlaceTerrainResourceClaimantFeedback
{
public:
	class Impl
	{
	public:
		Impl(PlaceTerrainResourceClaimantFeedback *owner, FeedbackParams *params, Drawable *drawable,
			const TerrainResourceBehaviorModuleData *data);
		void updateStringPos(ICoord2D *pos);
		void createPotentialClaimDecal();

	private:
		PlaceTerrainResourceClaimantFeedback *m_owner;
		FeedbackParams *m_params;
		Drawable *m_drawable;
		const TerrainResourceBehaviorModuleData *m_data;
		DisplayString *m_percentageString;
		ICoord2D m_stringPos;
		Shadow *m_claimDecal;
	};

private:
	Impl *m_impl;
};
typedef char PlaceTerrainResourceClaimantFeedbackImplSizeCheck[
	sizeof(PlaceTerrainResourceClaimantFeedback::Impl) == 0x20 ? 1 : -1];

#endif
