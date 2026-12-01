// LivingWorldAIBuilder: only the scoring methods used by the recovered wrappers are declared.
// Size and member layout are not established.
#pragma once
#ifndef BFME2_LIVING_WORLD_A_I_BUILDER_H
#define BFME2_LIVING_WORLD_A_I_BUILDER_H

#include "Common/GameType.h"

class Rva0059CFAACallee;
struct Rva0059CFAARegion;

class LivingWorldAIBuilder
{
public:
	Real rva0059CF34(Int playerIndex, Int count, Rva0059CFAACallee *callee, Rva0059CFAARegion *const &region);
	Real rva0059CFAA(Int playerIndex, Int count, Rva0059CFAACallee *callee, Rva0059CFAARegion *const &region);
	Real rva0059D1A9(Int playerIndex, Int count, Rva0059CFAACallee *callee, Rva0059CFAARegion *const &region);
	Real rva0059D1C3(Int playerIndex, Int count, Rva0059CFAACallee *callee, Rva0059CFAARegion *const &region);
};

#endif
