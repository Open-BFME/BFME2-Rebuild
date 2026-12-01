// GpuDrawModule.h: the particle module's snapshot identity.
//
// Retail's GetSnapshotName returns the literal class name "GpuDrawModule" and is
// referenced from slot 2 of the module's snapshot vtable.
#pragma once
#ifndef BFME2_GPUDRAWMODULE_H
#define BFME2_GPUDRAWMODULE_H

class GpuDrawModule
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
