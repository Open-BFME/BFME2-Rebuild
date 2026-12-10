// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002D2A9F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/Color.h"

// FUNCTION: BFME2 0x002D2A9F size=43 name=?GameGetColorComponents@@YAXHPAE000@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GameGetColorComponents(int color, unsigned char *red, unsigned char *green, unsigned char *blue, unsigned char *alpha)
{
	*alpha = (unsigned char)((unsigned int)color >> 24);
	*red = (unsigned char)(color >> 16);
	*green = (unsigned char)(color >> 8);
	*blue = (unsigned char)color;
}
// FUNCTION: BFME2 0x002D2ACA size=114 name=?Rva002D2ACAGet@@YAXHPAM000@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void GameGetColorComponentsReal(int color, float *red, float *green, float *blue, float *alpha)
{
	*alpha = (float)((unsigned int)color >> 24) * (1.0f / 255.0f);
	*red = (float)((color >> 16) & 0xFF) * (1.0f / 255.0f);
	*green = (float)((color >> 8) & 0xFF) * (1.0f / 255.0f);
	*blue = (float)(color & 0xFF) * (1.0f / 255.0f);
}
// FUNCTION: BFME2 0x002D2B3C size=94 name=?Rva0040BE00MultiplyColor@@YAHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int GameMultiplyColor(int first, int second)
{
	int alpha = ((first >> 24) & 0xFF) * ((second >> 24) & 0xFF) / 255;
	int red = ((first >> 16) & 0xFF) * ((second >> 16) & 0xFF) / 255;
	int green = ((first >> 8) & 0xFF) * ((second >> 8) & 0xFF) / 255;
	int blue = (first & 0xFF) * (second & 0xFF) / 255;
	return (((((alpha << 8) | red) << 8) | green) << 8) | blue;
}
// FUNCTION: BFME2 0x002D2B9A size=120 name=?Rva002D2B9ADarken@@YAHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int GameDarkenColor(int color, int percent)
{
	if (percent < 90 && percent > 0)
	{
		unsigned char red, green, blue, alpha;
		GameGetColorComponents(color, &red, &green, &blue, &alpha);
		red += red * percent / -100;
		green += green * percent / -100;
		blue += blue * percent / -100;
		return GameMakeColor(red, green, blue, alpha);
	}
	return color;
}
// FUNCTION: BFME2 0x002D2C12 size=6 name=?rva002D2C12@Rva005248D0@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002D2C18 size=9 name=?rva002D2C18@Rva005248D0@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
