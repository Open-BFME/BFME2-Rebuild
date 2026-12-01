// ButterflyDrawModule.h: the particle module's snapshot identity.
//
// Retail's GetSnapshotName returns the literal class name "ButterflyDrawModule" and is
// referenced from slot 2 of the module's snapshot vtable.
#pragma once
#ifndef BFME2_BUTTERFLYDRAWMODULE_H
#define BFME2_BUTTERFLYDRAWMODULE_H

class ButterflyDrawModule
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
