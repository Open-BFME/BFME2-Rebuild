// Credits.h: the scrolling credits roll the main menu starts (constructor 0x005B776E, SIZE 0x48).
#pragma once
#ifndef BFME2_CREDITS_H
#define BFME2_CREDITS_H

// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include "Common/SubsystemInterface.h"
#include "Common/UnicodeString.h"
#include <list>

class CreditsLine;
class INI;

class CreditsManager : public SubsystemInterface
{
public:
    virtual void update();
    void addText(AsciiString text);
    static const FieldParse m_creditsFieldParseTable[];

private:
    UnicodeString getUnicodeString(AsciiString text);
    typedef std::list<CreditsLine *> CreditsLineList;
    CreditsLineList m_creditLineList;
    CreditsLineList::iterator m_creditLineListIt;
    CreditsLineList m_displayedCreditLineList;
    int m_scrollRate;
    int m_scrollRatePerFrames;
    bool m_scrollDown;
    int m_titleColor;
    int m_positionColor;
    int m_normalColor;
    int m_currentStyle;
    bool m_isFinished;
    int m_framesSinceStarted;
    int m_normalFontHeight;
    int m_displayWidth;
    int m_displayHeight;
};

typedef char CreditsManagerSizeCheck[sizeof(CreditsManager) == 72 ? 1 : -1];

class Credits
{
public:
	Credits();										// 0x005B776E
	virtual Credits *destroy(unsigned int flags);	// slot 0: the scalar deleting destructor (flags 0 destroys without freeing)
	virtual void start();							// slot 1
	virtual void load();							// slot 2
	virtual void slot3();
	virtual void slot4();
	virtual void slot5();
	virtual void slot6();
	virtual void slot7();
	virtual void slot8();
	virtual void stop();							// slot 9

private:
	unsigned char m_state[0x44];
};
typedef char CreditsSizeCheck[sizeof(Credits)==0x48 ? 1 : -1];

extern Credits *g_Va00E06474;						// 0x00E06474: the live credits roll, if any

#endif
