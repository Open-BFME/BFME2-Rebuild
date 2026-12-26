// XferSTL.h: the free helpers that transfer whole STL containers.
#pragma once
#ifndef BFME2_XFERSTL_H
#define BFME2_XFERSTL_H

#include "Common/ObjectIDListType.h"
#include "Common/Vector.h"

class Coord3D;
class Xfer;

Xfer *xferSTLObjectIDList(Xfer *xfer, ObjectIDList *list);
Xfer *Rva00390911XferCoordVector(Xfer *xfer, _STL::vector<Coord3D> *vec);

#endif
