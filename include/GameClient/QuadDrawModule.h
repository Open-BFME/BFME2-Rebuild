// QuadDrawModule.h: the particle module's snapshot identity.
//
// Retail's GetSnapshotName returns the literal class name "QuadDrawModule" and is
// referenced from slot 2 of the module's snapshot vtable.
#pragma once
#ifndef BFME2_QUADDRAWMODULE_H
#define BFME2_QUADDRAWMODULE_H

class QuadDrawModule
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
