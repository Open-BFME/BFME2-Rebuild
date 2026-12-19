// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0055B266 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0055B266 size=54 name=?DoXfer@DefaultAlphaModuleInfo@FXParticleSystem@@UAEXAAVXfer@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055B367 size=53 name=?xfer@DefaultParticleAlphaModuleInfo@@QAEXPAVXfer@@@Z evidence=S:strong (vtable-slot) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055B39C size=61 name=?computeAlphaRate@Rva0055B39C@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055B3D9 size=62 name=?xfer@Rva0055B3D9@@UAEXPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055B417 size=54 name=?rva0055B417@Rva0055B417@@QBE_NH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055B44D size=60 name=??0DefaultAlphaModuleInfo@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055B489 size=165 name=?updateAlpha@Rva0055B39C@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055B65D size=216 name=?Rva0055B65DWriteHeader@@YAXPBXPAVFile@@PAI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055B863 size=106 name=?tintAllColors@DefaultColorModuleInfo@FXParticleSystem@@QAEXH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055B8CD size=70 name=?DoXfer@DefaultColorModuleInfo@FXParticleSystem@@UAEXAAVXfer@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055B96D size=80 name=?xfer@DefaultParticleColorModuleInfo@@UAEXPAVXfer@@@Z evidence=X:proven (snapshot-name|vtable-slot) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055B9BD size=128 name=?rva0055B9BD@Rva0055B9BDView@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055BA3D size=287 name=?rva0055BA3D@Rva0055B9BDView@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055BB5C size=82 name=?rva0055BB5C@Rva0055BB5C@@UAEXPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055BBAE size=139 name=?rva0055BBAE@RenderObjectParticleUpdateModule@@QAE_NH@Z evidence=P:provisional (vtable-slot-shared) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055BC39 size=82 name=??0DefaultColorModuleInfo@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "Common/Xfer.h"
#include "GameClient/FXParticleSystem/DefaultAlphaModuleInfo.h"
#include "Draft/FXParticleSystem/DefaultColorModuleInfo.h"

Xfer &xferRandomVariable(Xfer &xfer, GameClientRandomVariable &variable);

namespace FXParticleSystem {

void DefaultAlphaModuleInfo::DoXfer(Xfer &xfer)
{
	xfer.Version1();
	for (int i = 0; i < 8; ++i)
	{
		xferRandomVariable(xfer, m_keyframes[i].alpha);
		xfer == m_keyframes[i].time;
	}
}

void DefaultColorModuleInfo::tintAllColors(int color)
{
	RGBColor tint(color);
	for (int i = 1; i < 8; ++i)
	{
		m_keyframes[i].color.red *= tint.red;
		m_keyframes[i].color.green *= tint.green;
		m_keyframes[i].color.blue *= tint.blue;
	}
	m_randomTint.setRange(0.0f, 0.0f, GameClientRandomVariable::UNIFORM);
}

void DefaultColorModuleInfo::DoXfer(Xfer &xfer)
{
	xfer.Version1();
	for (int i = 0; i < 8; ++i)
	{
		xfer == m_keyframes[i].color;
		xfer == m_keyframes[i].time;
	}
	xferRandomVariable(xfer, m_randomTint);
}

}
