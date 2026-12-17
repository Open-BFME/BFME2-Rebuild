// AptInGameChat.h: the in-game chat entry screen ("InGameChat.apt").
//
// Target facts (retail game.dat, RVAs; table addresses are VAs):
//  - Constructor 0x004E8B38 (one argument for _bfme_AptGameWindow's constructor 0x0051268C), destructor 0x004E83EB, tables VA
//    0x00862630 (primary) and 0x0086262C (AptCallbackHost secondary). SIZE 0x288 (screen factory 0x002D1F3D). The screen instance is the
//    map's g_Va00E04478 (an int-typed global in the map; this tree declares it as the screen pointer).
//  - Members: +0x27C the step (0 at construction; OnInitialized moves 0 to 1, rva004E8213 sets 4; 0x004E8620's update closes the
//    chat in step 2 and clears the chat window in step 4), +0x280 not touched by the rows, +0x284 the text entry gadget (0 at
//    construction) that Rva004E84AB clears with GadgetTextEntrySetText.
#pragma once
#ifndef BFME2_APTINGAMECHAT_H
#define BFME2_APTINGAMECHAT_H

#include "GameClient/BfmeAptGameWindow.h"

class AptInGameChat : public _bfme_AptGameWindow
{
public:
	AptInGameChat(void *);							// 0x004E8B38
	virtual ~AptInGameChat();

	virtual WindowMsgHandledType input(unsigned int message, unsigned int key, unsigned int state);	// The Escape and Enter keys close the chat
	virtual WindowMsgHandledType system(unsigned int message, unsigned int data1, unsigned int data2);	// The text entry's Enter (0x4031) sends the chat

	void OnInitialized(const char *);
	void rva004E8213(const char *);
	void rva004E8220(int);							// Moves step 1 on to 2

	static void OpenScreen(int);					// 0x004E8258: opens the chat for a receiver group
	void Send(const char *);

	int m_step;										// +0x27C
	int m_x280;										// +0x280
	void InitGadgets(const char *, void *, GameWindow *);	// Binds the chat entry
	GameWindow *m_entry;							// +0x284
};
typedef char AptInGameChatSizeCheck[sizeof(AptInGameChat)==0x288 ? 1 : -1];

#endif
