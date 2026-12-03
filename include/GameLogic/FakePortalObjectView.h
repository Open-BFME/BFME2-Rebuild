// FakePortalObjectView.h: the Object fields the fake pathfind portal lookup
// reads at their retail offsets; the null-terminated behavior module list
// sits at +0x244.
#pragma once
#ifndef BFME2_FAKEPORTALOBJECTVIEW_H
#define BFME2_FAKEPORTALOBJECTVIEW_H

class BehaviorModule;

struct FakePortalObjectView
{
	unsigned char m_unknown000[0x244];		// 0x000
	BehaviorModule **m_behaviors;			// 0x244
};
// SIZE 0x248

#endif
