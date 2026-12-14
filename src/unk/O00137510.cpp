// dxsdk
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
#include "WW3D2/DX8Caps.h"

// object=O00137510 name-evidence=Z
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00137510 size=7 name=?Support_ModAlphaAddClr@DX8Caps@@QBE_NXZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere

// FUNCTION: BFME2 0x00137520 size=7 name=?Is_Fog_Allowed@DX8Caps@@QBE_NXZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere

// FUNCTION: BFME2 0x00137530 size=7 name=?Get_Vendor@DX8Caps@@QBEIXZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// Retail keeps uncalled out-of-line copies of these header inlines; taking their addresses emits them.
bool (DX8Caps::*DX8CapsSupportModAlphaAddClr)() const = &DX8Caps::Support_ModAlphaAddClr;
bool (DX8Caps::*DX8CapsIsFogAllowed)() const = &DX8Caps::Is_Fog_Allowed;
unsigned (DX8Caps::*DX8CapsGetVendor)() const = &DX8Caps::Get_Vendor;
