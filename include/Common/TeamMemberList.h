// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// TeamMemberList.h: Zero Hour's inline body of Team::iterate_TeamMemberList (MAKE_DLINK_HEAD, GameCommon.h) without its
// debug check. Team.h only declares the function, because the member pointer needs the complete Object.
#pragma once
#ifndef BFME2_TEAMMEMBERLIST_H
#define BFME2_TEAMMEMBERLIST_H

#include "Common/Team.h"
#include "GameLogic/Object.h"

inline DLINK_ITERATOR<Object> Team::iterate_TeamMemberList() const
{
	return DLINK_ITERATOR<Object>(m_dlinkhead_TeamMemberList, &Object::dlink_next_TeamMemberList);
}

#endif
