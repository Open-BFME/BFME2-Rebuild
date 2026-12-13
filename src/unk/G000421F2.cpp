// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
#include "GameLogic/GameLogic.h"
#include "GameLogic/FPModeScope.h"

void setFPMode();
// object=G000421F2 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000421F2 size=4 name=?get@Rva000421F2ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000421F6 size=7 name=?get@Rva000421F6ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000421FD size=21 name=?rva000421FD@GameLogic@@QAEXXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
void GameLogic::enterFPMode()
{
	if (m_unk0x1B4 == 0)
		setFPMode();
	++m_unk0x1B4;
}
// FUNCTION: BFME2 0x00042212 size=7 name=?dec@GameLogic@@QAEXXZ evidence=S:strong (position+fit) tier=B hypothesis:mm1-gap-unit
void GameLogic::dec()
{
	--m_unk0x1B4;
}
// FUNCTION: BFME2 0x00042219 size=28 name=?rva0042219@GameLogic@@QAE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Bool GameLogic::rva0042219()
{
	return m_gameMode != 9 && m_gameMode != 4 && m_gameMode != 7;
}
// FUNCTION: BFME2 0x00042235 size=23 name=?isInMultiplayerGame@GameLogic@@QAE_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Bool GameLogic::isInMultiplayerGame()
{
	return m_gameMode == 1 || m_gameMode == 5;
}
// FUNCTION: BFME2 0x0004224C size=22 name=??0FPModeScope@@QAE@XZ evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
FPModeScope::FPModeScope()
{
	if (TheGameLogic)
		TheGameLogic->enterFPMode();
}
// FUNCTION: BFME2 0x00042279 size=7 name=?get@Rva00042279DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00042280 size=7 name=?get@Rva00042280LeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0004228B size=7 name=?get@Rva0004228BDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00042292 size=7 name=?get@Rva00042292DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00042299 size=7 name=?get@Rva00042299LeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000422A0 size=27 name=?Rva000422A0Atan2@@YANMM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include <math.h>
// FUNCTION: BFME2 0x000422BB size=18 name=?Rva000422BBCeil@@YANM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000422CD size=25 name=?atan2@@YAMMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retain the runtime header's inline overload until its original caller is recovered.
float (*const Atan2Float)(float, float) = &atan2;
// FUNCTION: BFME2 0x000422E6 size=13 name=?Float_To_Long@WWMath@@SAJM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000422F3 size=6 name=?rva000422F3@Rva000422F3@@SA_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "WW3D2/WW3D.h"
// FUNCTION: BFME2 0x000422F9 size=10 name=?rva000422F9@Rva000422F3@@SAX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// Retain the header's inline copy until its original caller is recovered.
void (*SetThumbnailEnabled)(bool) = &WW3D::Set_Thumbnail_Enabled;
// FUNCTION: BFME2 0x00042303 size=10 name=?rva00042303@Rva000422F3@@SAX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// Retain the header's inline copy until its original caller is recovered.
void (*SetScreenUVBias)(bool) = &WW3D::Set_Screen_UV_Bias;
// FUNCTION: BFME2 0x0004230D size=10 name=?rva0004230D@Rva000422F3@@SAXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00042317 size=10 name=?rva00042317@Rva000422F3@@SAX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// Retain the header's inline copy until its original caller is recovered.
void (*EnableStaticSortLists)(bool) = &WW3D::Enable_Static_Sort_Lists;
// FUNCTION: BFME2 0x00042321 size=7 name=?get@Rva00042321DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00042328 size=7 name=?get@Rva00042328DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0004233A size=82 name=?Inv_Sqrt@WWMath@@SIMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "WWMath/Vector2.h"
// FUNCTION: BFME2 0x0004238C size=20 name=?Length2@Vector2@@QBEMXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retain the header's inline copy until its original caller is recovered.
Real (Vector2::*Vector2LengthSquared)() const = &Vector2::Length2;
