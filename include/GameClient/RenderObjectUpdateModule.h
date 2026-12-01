// RenderObjectUpdateModule.h: the particle module's snapshot identity.
//
// Retail's GetSnapshotName returns the literal class name "RenderObjectUpdateModule" and is
// referenced from slot 2 of the module's snapshot vtable.
#pragma once
#ifndef BFME2_RENDEROBJECTUPDATEMODULE_H
#define BFME2_RENDEROBJECTUPDATEMODULE_H

class RenderObjectUpdateModule
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
