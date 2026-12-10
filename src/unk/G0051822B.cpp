#include "GameClient/GadgetSlider.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0051822B name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0051822B size=27 name=?GadgetSliderGetMinMax@@YAXPAVGameWindow@@PAH1@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GadgetSliderGetMinMax(GameWindow *window, int *minimum, int *maximum)
{
	SliderData *data = getSliderData(window);
	*maximum = data->m_maxVal;
	*minimum = data->m_minVal;
}
