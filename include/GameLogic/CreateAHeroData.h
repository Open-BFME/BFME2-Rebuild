// CreateAHeroData.h: a Create-a-Hero hero's saved state. SIZE 0x140.
//
// Target facts (retail RVAs): the object is built by 0x00409C3D (value) and
// 0x00409D4D (copy), and its vtable (VA 0x00C38D88) is installed there. The
// deleting destructor is 0x00409D31 and calls 0x00409285. The Snapshot base
// occupies +0x00. GetSnapshotName 0x00409353 returns the literal name
// "CreateAHeroData". The fifteen level records at +0x80 (12 bytes each) are
// constructed by 0x00409CFD and destroyed by 0x004092D5.
//
// Open: the vtable's slot 3 (xfer) and slot 4 (Update) name retail functions
// that the ledger spells as CreateAHeroHero members (0x00408C11, 0x004083FF),
// and CreateAHeroHero's bodies operate on this same object. The member layout
// follows the constructor, the destructor and operator= (0x00409359), which
// build, destroy and copy every member in order.
#pragma once
class Image;
#ifndef BFME2_CREATEAHERODATA_H
#define BFME2_CREATEAHERODATA_H

#include <vector>
#include <map>
#include <stddef.h>
#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include "Common/Snapshot.h"

enum { CAH_MAX_EXP_LEVELS = 15 };

// Named stat values (+0x50): the key is a stat's name, the payload its value.
// The payload's type name must stay so that the instantiated
// map symbols keep retail's identity.
struct TreeHintPayload001F8ACB
{
	unsigned int value;
};

typedef _STL::map<AsciiString, TreeHintPayload001F8ACB> StringPayloadMap;

// Bling ids by bling key: each value is the id list of one bling group (retail's
// tree node carries the list at node+0x14 and +0x18).
typedef _STL::map<Int, _STL::vector<UnsignedInt> > IntegerVectorMap;
// A bling group's tree node: the key and the list of ids.
typedef _STL::_Rb_tree_node<_STL::pair<const Int, _STL::vector<UnsignedInt> > > CreateAHeroBlingTreeNode;

// One experience level's button: a command button name and two scalar words.
// SIZE 0xC. Constructor 0x004071D7 takes (name, level, value).
class BfmeHeroElement005C39DE
{
public:
	BfmeHeroElement005C39DE() : text(), word4(0), word8(0) {}			// 0x004071F7
	BfmeHeroElement005C39DE(const AsciiString &name, UnsignedInt level, UnsignedInt value)
		: text(name), word4(level), word8(value) {}						// 0x004071D7

	void xferCrc(Xfer *xfer, class CreateAHeroCrc *crc);				// xfers the record into the hero's CRC

	AsciiString text;		// +0x0, the command button name ("CommandBotton")
	UnsignedInt word4;		// +0x4: the experience level it was set for ("ExpLevel")
	UnsignedInt word8;		// +0x8: the value stored for that level ("ButtonIndex")
};

class CreateAHeroData : public Snapshot
{
public:
	CreateAHeroData(Int id = 0, Int heroClass = 0, Int heroSubclass = 0,
		const UnicodeString &name = UnicodeString::TheEmptyString,
		Int red = -1, Int green = 0xFF707070, Int blue = -1);	// 0x00409C3D
	CreateAHeroData(const CreateAHeroData &other);		// 0x00409D4D
	CreateAHeroData &operator=(const CreateAHeroData &other);	// 0x00409359
	virtual ~CreateAHeroData();							// 0x00409285
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName() const;		// 0x00409353
	virtual void xfer(Xfer *xfer);

	ObjectID getID() const { return m_id; }
	const UnicodeString &getName() const { return m_name; }
	Int getHeroClass() const { return m_heroClass; }
	Int getHeroSubclass() const { return m_heroSubclass; }
	const AsciiString &getFileName() const { return m_fileName; }	// the +0x4C save file name
	Bool isDefault() const { return m_isDefault; }		// the +0x48 flag (0x005B5C02 and 0x005B5C70 read it inline)
	Bool rva00407A6A(const UnicodeString &name);			// 0x00407A6A: stores a changed name (flag bit 0x10)
	bool rva0040732C();									// 0x0040732C: resets the level records
	bool GetStat(const AsciiString &key, UnsignedInt *out);			// 0x004080DD
	Int GetAwardCount();								// 0x00406E7D: the awards of this hero's class and subclass
	void xferHero(Xfer *xfer);							// 0x00406EBF: xfer with the in-xfer flag raised
	UnsignedInt GetStatValue(const NameKeyType *nameKeyType);		// 0x00408109

	// The manager reads the class and sub-class indices directly (retail 0x0021B670 is a CreateAHeroManager member).
	friend class CreateAHeroManager;
	friend class HeroListSorter;						// the hero list's sort order 0x005B61B3 reads the name, class, sub-class and default flag
	friend class AptMpGameSetup;						// SetSlotHeroData 0x0043DD34 reads the class, sub-class and default flag

protected:
	ObjectID m_id;										// +0x04, the hero's object id (DoXfer's ID tag)
	UnicodeString m_name;								// +0x08: the hero's name (the value constructor 0x00409C3D copies its argument here; the create-a-hero name page reads it)
	Int m_heroClass;									// +0x0C
	Int m_heroSubclass;									// +0x10
	_STL::map<Int, Int> m_bling;						// +0x14, bling id lists by group
	_STL::map<Int, Int> m_priorBling;					// +0x20, the previous bling set
	Int m_red;											// +0x2C, colour word
	Int m_green;										// +0x30, colour word
	Int m_blue;											// +0x34, colour word
	UnsignedInt m_state38;								// +0x38, state flags (bit 2: bling changed)
	_STL::vector<AsciiString> m_buttonList;				// +0x3C, the command button names (InitButtonList fills it)
	Bool m_isDefault;									// +0x48, set for the default hero of a faction (the ctor 0x00409C3D clears it; GetDefaultHero 0x0021A6C8 tests it)
	AsciiString m_fileName;								// +0x4C, the hero's save file name (a named hero is written out on destruction)
	StringPayloadMap m_map50;							// +0x50, stat values by name
	_STL::vector<bool> m_earnedAwards;					// +0x5C, one flag per award (UpdateAwardEarnedFlags)
	Bool m_inXfer;										// +0x70, raised while xferHero runs
	Bool m_updateAwards;								// +0x71
	IntegerVectorMap m_blingIds;						// +0x74, bling id lists by key

public:
	BfmeHeroElement005C39DE m_buttons[CAH_MAX_EXP_LEVELS];	// +0x80
	UnsignedInt m_savedCrc;								// +0x134, the CRC the hero's xfer last stored
	const Image *m_portraitImage;						// +0x138, the hero drawable's portrait image
	const Image *m_buttonImage;						// +0x13C getButtonImage 0x0033B634 returns it when set (role name)
};
typedef char CreateAHeroData_off_m_buttons[(offsetof(CreateAHeroData, m_buttons) == 0x80) ? 1 : -1];
typedef char CreateAHeroData_size[(sizeof(CreateAHeroData) == 0x140) ? 1 : -1];

#endif
