// cl: /O1
#include "GameClient/GameWindow.h"
#include "GameClient/Image.h"
#include "GameClient/GadgetComboBox.h"
#include "GameClient/GadgetListBox.h"
// Forwarders over the draw-state setters of GameWindow. Every window keeps nine draw records per state group
// (enabled, disabled, hilite; GameWindow::m_instData.m_*DrawData[9]); each forwarder sets the image, colour or
// border colour of one record. Retail has one per group, field and index. The role of indices 4 to 7 is not
// recovered, so these keep the ledger spellings (Rva...) instead of invented names; the index is the first
// argument of the setter they call.
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002C0292 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
static inline GadgetListBoxData *getListBoxData(GameWindow *window)
{
	return static_cast<GadgetListBoxData *>(window->winGetUserData());
}
static inline GadgetComboBoxData *getComboBoxData(GameWindow *window)
{
	return static_cast<GadgetComboBoxData *>(window->winGetUserData());
}
// FUNCTION: BFME2 0x002C0292 size=7 name=?get@Rva002C0292DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002C0299 size=7 name=?get@Rva002C0299DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002C02A0 size=16 name=?Rva002C02A0@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C02A0(GameWindow *window, const Image *image)
{
	return window->winSetEnabledImage(4, image);
}
// FUNCTION: BFME2 0x002C02B0 size=16 name=?Rva002C02B0@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C02B0(GameWindow *window, const Image *image)
{
	return window->winSetDisabledImage(4, image);
}
// FUNCTION: BFME2 0x002C02C0 size=16 name=?Rva002C02C0@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C02C0(GameWindow *window, const Image *image)
{
	return window->winSetHiliteImage(4, image);
}
// FUNCTION: BFME2 0x002C02D0 size=23 name=?GadgetListBoxGetDownButton@@YAPAVGameWindow@@PAV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
GameWindow * GadgetListBoxGetDownButton(GameWindow *listBox)
{
	GadgetListBoxData *data = getListBoxData(listBox);
	if (data && data->m_upButton)
		return data->m_upButton;
	return 0;
}
// FUNCTION: BFME2 0x002C02E7 size=23 name=?GadgetListBoxGetSlider@@YAPAVGameWindow@@PAV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
GameWindow * GadgetListBoxGetSlider(GameWindow *listBox)
{
	GadgetListBoxData *data = getListBoxData(listBox);
	if (data && data->m_downButton)
		return data->m_downButton;
	return 0;
}
// FUNCTION: BFME2 0x002C02FE size=23 name=?GadgetComboBoxGetEditBox@@YAPAVGameWindow@@PAV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
GameWindow *GadgetComboBoxGetEditBox(GameWindow *comboBox)
{
	GadgetComboBoxData *data = getComboBoxData(comboBox);
	if (data && data->m_editBox)
		return data->m_editBox;
	return 0;
}
// FUNCTION: BFME2 0x002C0315 size=23 name=?bfmeGo925A@@YAPAXPAVBfmeKeyLC@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002C032C size=23 name=?GadgetComboBoxGetListBox@@YAPAVGameWindow@@PAV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
GameWindow *GadgetComboBoxGetListBox(GameWindow *comboBox)
{
	GadgetComboBoxData *data = getComboBoxData(comboBox);
	if (data && data->m_dropDownButton)
		return data->m_dropDownButton;
	return 0;
}
// FUNCTION: BFME2 0x002C0343 size=16 name=?Rva002C0343@@YAHPAVGameWindow@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C0343(GameWindow *window, int color)
{
	return window->winSetEnabledColor(4, color);
}
// FUNCTION: BFME2 0x002C0353 size=16 name=?Rva002C0353@@YAHPAVGameWindow@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C0353(GameWindow *window, int color)
{
	return window->winSetEnabledBorderColor(4, color);
}
// FUNCTION: BFME2 0x002C0363 size=16 name=?Rva002C0363@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C0363(GameWindow *window, const Image *image)
{
	return window->winSetEnabledImage(5, image);
}
// FUNCTION: BFME2 0x002C0373 size=16 name=?Rva002C0373@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C0373(GameWindow *window, const Image *image)
{
	return window->winSetEnabledImage(6, image);
}
// FUNCTION: BFME2 0x002C0383 size=16 name=?Rva002C0383@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C0383(GameWindow *window, const Image *image)
{
	return window->winSetEnabledImage(7, image);
}
// FUNCTION: BFME2 0x002C0393 size=16 name=?Rva002C0393@@YAHPAVGameWindow@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C0393(GameWindow *window, int color)
{
	return window->winSetDisabledColor(4, color);
}
// FUNCTION: BFME2 0x002C03A3 size=16 name=?Rva002C03A3@@YAHPAVGameWindow@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C03A3(GameWindow *window, int color)
{
	return window->winSetDisabledBorderColor(4, color);
}
// FUNCTION: BFME2 0x002C03B3 size=16 name=?Rva002C03B3@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C03B3(GameWindow *window, const Image *image)
{
	return window->winSetDisabledImage(5, image);
}
// FUNCTION: BFME2 0x002C03C3 size=16 name=?Rva002C03C3@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C03C3(GameWindow *window, const Image *image)
{
	return window->winSetDisabledImage(6, image);
}
// FUNCTION: BFME2 0x002C03D3 size=16 name=?Rva002C03D3@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C03D3(GameWindow *window, const Image *image)
{
	return window->winSetDisabledImage(7, image);
}
// FUNCTION: BFME2 0x002C03E3 size=16 name=?Rva002C03E3@@YAHPAVGameWindow@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C03E3(GameWindow *window, int color)
{
	return window->winSetHiliteColor(4, color);
}
// FUNCTION: BFME2 0x002C03F3 size=16 name=?Rva002C03F3@@YAHPAVGameWindow@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C03F3(GameWindow *window, int color)
{
	return window->winSetHiliteBorderColor(4, color);
}
// FUNCTION: BFME2 0x002C0403 size=16 name=?Rva002C0403@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C0403(GameWindow *window, const Image *image)
{
	return window->winSetHiliteImage(5, image);
}
// FUNCTION: BFME2 0x002C0413 size=16 name=?Rva002C0413@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C0413(GameWindow *window, const Image *image)
{
	return window->winSetHiliteImage(6, image);
}
// FUNCTION: BFME2 0x002C0423 size=16 name=?Rva002C0423@@YAHPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva002C0423(GameWindow *window, const Image *image)
{
	return window->winSetHiliteImage(7, image);
}
// FUNCTION: BFME2 0x002C0433 size=42 name=?GadgetButtonSetEnabledImage_Rva002C0433@@YAXPAVGameWindow@@PBVImage@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void GadgetButtonSetEnabledImage_Rva002C0433(GameWindow *window, const Image *image)
{
	window->winSetEnabledImage(0, image);
	window->winSetEnabledImage(5, 0);
	window->winSetEnabledImage(6, 0);
}
