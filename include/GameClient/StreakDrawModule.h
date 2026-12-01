// StreakDrawModule.h: the particle module's snapshot identity.
//
// Retail's GetSnapshotName returns the literal class name "StreakDrawModule" and is
// referenced from slot 2 of the module's snapshot vtable.
#pragma once
#ifndef BFME2_STREAKDRAWMODULE_H
#define BFME2_STREAKDRAWMODULE_H

class StreakDrawModule
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
