// GadgetTextEntry.h: the text entry gadget's free-function interface, declared from the
// names retail's own map carries (decorated names demangled; every one is a plain
// cdecl function that takes the window first). The per-gadget data struct lives in
// the window's instance data, so none of it is exposed here. Each
// declaration's comment is its retail RVA. Evidence: map identities only; the data
// layouts behind them are recovered with the functions that use them.
#pragma once
#ifndef BFME2_GADGETTEXTENTRY_H
#define BFME2_GADGETTEXTENTRY_H

#include "GameClient/GameWindow.h"

class AsciiString;
class UnicodeString;
class GameFont;
class Image;
class DisplayString;

// The validation flags the script parser sets for a text entry (GadgetTextEntrySetValidationFlags 0x0032060D
// writes the same word): the order of the NUMERICALONLY, ALPHANUMERICALONLY and ASCIIONLY keys in a window block.
enum
{
	GADGET_ENTRY_ASCII_ONLY = 0x10,
	GADGET_ENTRY_NUMERICAL_ONLY = 0x20,
	GADGET_ENTRY_ALPHANUMERICAL_ONLY = 0x40
};

// The text entry's user data and the script parser's template.
struct _EntryData
{
	DisplayString *m_text;				// +0x00 (GadgetTextEntrySetFont)
	DisplayString *m_sText;				// +0x04
	DisplayString *m_constructText;
	unsigned int m_validationFlags;		// +0x0C
	short m_maxTextLen;					// +0x10
	bool m_secretText;					// +0x12
	bool m_textChanged;					// +0x13 (set by every edit, cleared when the edit is reported done)
	bool m_mouseOver;					// +0x14 (GadgetTextEntryInput 0x00320DA9, mouse entering and leaving)
	bool m_receivedUnichar;
	bool m_drawTextFromStart;
	GameWindow *m_constructList;
	unsigned short m_charPos;		// +0x1C (HasSelection 0x00444016 compares it with the next word; every use is unsigned)
	unsigned short m_conCharPos;		// +0x1E (the other end of the selection)
	unsigned short m_compositionCharPos;
	unsigned int m_firstVisibleChar;	// +0x24 (GadgetTextEntrySetCursorPosition 0x00320737 scrolls the text with it)
};
typedef _EntryData GadgetTextEntryData;

inline GadgetTextEntryData *getTextEntryData(GameWindow *window) { return (GadgetTextEntryData *)window->winGetUserData(); }

void GadgetTextEntrySetText(GameWindow *, UnicodeString);	// 0x002C17EB
class BfmeKeyLC;
void GadgetTextEntrySetMaxChars(BfmeKeyLC *, unsigned short);	// 0x00433D07 (the map's spelling)
void GadgetTextEntrySetValidationFlags(GameWindow *, int);	// 0x0032060D
void GadgetTextEntrySetFont(GameWindow *, GameFont *);	// 0x00320641
void GadgetTextEntrySetCursorPosition(GameWindow *, unsigned int);	// 0x00320737
WindowMsgHandledType GadgetTextEntrySystem(GameWindow *, unsigned int, unsigned int, unsigned int);	// 0x003207F5
UnicodeString GadgetTextEntryGetText(GameWindow *);	// 0x00320AAB
bool GadgetTextEntryUpdateComposition(GameWindow *);	// 0x00320B3C
bool GadgetTextEntryInsertCharacter(GameWindow *, unsigned int);	// 0x00320C6F
WindowMsgHandledType GadgetTextEntryInput(GameWindow *, unsigned int, unsigned int, unsigned int);	// 0x00320DA9
void GadgetTextEntrySetTextColor(GameWindow *, int);	// 0x00322430
bool GadgetTextEntryHasSelection(GameWindow *);	// 0x00444016

#endif
