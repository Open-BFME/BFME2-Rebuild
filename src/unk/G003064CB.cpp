// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003064CB name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/Xfer.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"

// FUNCTION: BFME2 0x003064CB size=350 name=?xferUpgradeMask@@YAXPAVXfer@@PAVRva00291440@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030662A size=217 name=?Rva0030662AXfer@@YAXPAVXfer@@ABVRva0036CA00Str@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00306703 size=87 name=?Rva00306703Xfer@@YAPAVXfer@@PAV1@PAPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Xfer *XferObjectPtr(Xfer *xfer, Object **object)
{
	if (xfer->IsLoading())
	{
		ObjectID id;
		XferObjectID(xfer, &id);
		*object = TheGameLogic->findObjectByID(id);
	}
	else
	{
		ObjectID id = INVALID_ID;
		if (*object)
			id = (*object)->getID();
		XferObjectID(xfer, &id);
	}
	return xfer;
}

// FUNCTION: BFME2 0x0030675A size=7 name=?rva0030675A@Rva0030675AOwner@@QAEPBVCoord3D@@XZ evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00306761 size=8 name=?clear@Rva00306761WordPair@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00306769 size=25 name=?Rva00306769Forward@@YGXPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
