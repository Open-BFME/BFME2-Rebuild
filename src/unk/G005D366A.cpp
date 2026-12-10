// cl: /O1
#include "GameClient/AptPlayer.h"
#include "GameClient/StrategicHUDRegionLabel.h"
int Rva0050E9FEAptCall(AptPlayer *, int, const char *, const char *, const char **);
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005D366A name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005D366A size=103 name=?SetRegionNameString@StrategicHUD@@YAXIABVAsciiString@@ABVUnicodeString@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void StrategicHUD::SetRegionNameString(unsigned int level, const AsciiString &name, const UnicodeString &text)
{
	AsciiString label;
	label.format("APT:_level%u.%s_RegionName", level, name.str());
	g_bfmeAptWindowManager->bfmeSetText(label, text, false);
}

// FUNCTION: BFME2 0x005D3776 size=123 name=?rva005D3776@Rva005D3776@@QAEXPBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva005D3776::rva005D3776(const Image *image)
{
	if (image != m_image)
	{
		AsciiString clip;
		clip.format("_level%u.%s_RegionImage", m_level, m_name.str());
		if (image)
			m_images.rva00524725(clip, image);
		else
			m_images.rva00524306(clip);
		m_image = image;
	}
}

// FUNCTION: BFME2 0x005D37F1 size=85 name=?rva005D37F1@Rva005D37F1@@QAEX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva005D37F1::rva005D37F1(bool visible)
{
	if (visible != m_visible)
	{
		const char *state = visible ? "_show" : "_hide";
		Rva0050E9FEAptCall(g_bfmeAptWindowManager, m_level, m_name.str(), "SetState", &state);
		m_visible = visible;
	}
}

// FUNCTION: BFME2 0x005D3846 size=53 name=?rva005D3846@Rva005D3846@@QAEXABVUnicodeString@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva005D3846::rva005D3846(const UnicodeString &text)
{
	if (text != m_text)
	{
		StrategicHUD::SetRegionNameString(m_level, m_name, text);
		m_text = text;
	}
}
