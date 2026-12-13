// AptMpGameRules.h: the rules sub-panel of AptMpGameSetup (ten rule gadgets: combo boxes and check boxes).
//
// Target facts (retail game.dat, RVAs; table addresses are VAs):
//  - The panel embeds it at +0xD0 (0xC0 bytes) as the class the map spells Rva0043DABD, whose constructor 0x0043DAA5 runs this
//    class's constructor 0x0057EDB2 and stores the table VA 0x0083D954 (two slots: the deleting destructor and the stub 0x0043FE01
//    taking (int, bool)). AptMpGameSetup's AptCallbackHost base is repeated here: the first 0x58 bytes are an AptCallbackHost.
//  - Members (offsets from the sub-object): +0x58 the link to the game being set up (the same GameInfoTarget AptMpGameSetup holds),
//    +0x5C an int, +0x60 the rule set (the argument 0x00559F7E/0x00559F95/0x00559FAC take), +0x64..+0x6F and +0x70..+0x7B two
//    vectors, +0x7C the array of ten gadget pointers (0x00 when a gadget is absent), +0x80 its end, +0x84 an int, +0x88 a flag that
//    UpdateRuleGadget clears while it writes and sets afterwards, +0x89 a flag (set once the gadgets are populated), +0x8C the ten rule
//    values (ints), then 0x0C bytes up to 0xC0.
#pragma once
#ifndef BFME2_APTMPGAMERULES_H
#define BFME2_APTMPGAMERULES_H

#include <vector>
#include "GameClient/AptCallbackHost.h"

class GameWindow;
// a vector of gadget pointers (the two vectors at +0x64 and +0x70)
struct AptMpGameRulesWidgets : public _STL::vector<GameWindow *>
{
	void rva0057EF0A(unsigned int count);					// resizes the list, filling with null
};
class GameInfoTarget;
class GameInfo;

class AptMpGameRules : public AptCallbackHost
{
public:
	virtual ~AptMpGameRules();										// slot 0
	virtual void OnRuleChanged(int, bool);							// slot 1 (0x0043FE01: the stub of the embedded class hands the change to the panel instance's rva0043FC1F)

	bool rva0057E707(int, GameWindow *, int);						// The rules panel's window message handler
	void EnableRuleGadget(int, bool);							// 0x0057E59B: enables or disables one rule gadget (the map spells its owner Rva0057E97A)
	void ExternFunc(int, char *, bool);
	void UpdateRuleGadget(int);
	void rva0057E6C1();											// UpdateRuleGadget for every rule
	int GetGadgetValue(int);
	bool rva0057ED2B();
	void rva0057E97A();											// Enables each gadget whose state is 1 when the local player hosts
	void rva0057E9ED(unsigned int index, int state);			// Stores one gadget state
	void PopulateComboBoxes();
	void PopulateCheckBoxes();
	void InitGadgets(const char *, void *, GameWindow *);
	void rva0057EF18();
	void SetRuleSet(int);
	void rva0057EF46(AptMpGameRulesWidgets *, const char *, GameWindow *);
	void Reset(const char *);
	void rva0057E779(int, int);									// Stores a rule value and refreshes its gadget

	GameInfoTarget *m_target;										// +0x58
	int m_x5C;														// +0x5C
	int m_ruleSet;													// +0x60
	AptMpGameRulesWidgets m_vector64;									// +0x64 (4-byte entries; rva0057ED2B compares its size with 0x00559F7E)
	AptMpGameRulesWidgets m_vector70;									// +0x70 (4-byte entries; compared with 0x00559F95)
	_STL::vector<GameWindow *> m_gadgets;							// +0x7C (+0x80 end, +0x84 capacity)
	bool m_updating;												// +0x88
	bool m_populated;												// +0x89
	unsigned char m_pad8A[2];
	int m_values[10];												// +0x8C
	_STL::vector<int> m_ruleStates;									// +0xB4: one state per gadget (1 enables the gadget for the host)
};
typedef char AptMpGameRulesSizeCheck[sizeof(AptMpGameRules)==0xC0 ? 1 : -1];

#endif
