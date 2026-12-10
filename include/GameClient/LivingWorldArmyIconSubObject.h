// War of the Ring army icon sub-object. The army icon allocates 0xC8 bytes
// for each one; its constructor installs a 19-slot table over the shared icon
// sub-object base.
#pragma once

#include "GameLogic/LivingWorldArmy.h"

class Vector3;
class AsciiString;
struct FieldParse;
class LivingWorldArmyIconSubObject;

// Drawing settings shared by icon sub-objects; only the observed flags are named.
class LivingWorldIconSubObjectTemplate
{
public:
	unsigned char m_unk0x00[0x58];
	unsigned int m_stateMask;				// +0x58, one bit per sub-object state
	unsigned char m_unk0x5C;
	bool m_unk0x5D;							// +0x5D, gates the forwarded slot 7 call
	bool m_unk0x5E;							// +0x5E, additionally requires the sub-object flag
};

// Template the INI loader builds for a building icon sub-object; its constructor
// takes the template name.
class Rva0056BDC8
{
public:
	Rva0056BDC8(const AsciiString &name);

	unsigned char m_unk0x00[0x64];
};

// Field tables parsed into a Rva0056BDC8.
const FieldParse *getIconSubObjectTemplateBaseFieldParse();
extern const FieldParse TheIconSubObjectTemplateFieldParse[];

// Base shared by the icon sub-objects.
class Rva005C41C9
{
public:
	virtual ~Rva005C41C9();					// slot 0
	virtual void unknownSlot1();
	virtual void unknownSlot2();
	virtual void unknownSlot3();
	virtual void unknownSlot4();
	virtual void unknownSlot5();
	virtual void unknownSlot6();
	virtual void unknownSlot7(unsigned int value);	// slot 7, forwarded as one stack dword
	virtual void unknownSlot8();
	virtual void unknownSlot9();
	virtual void unknownSlot10();
	virtual void unknownSlot11();
	virtual void setVisible(unsigned char visible);	// slot 12
	virtual bool unknownSlot13();
	virtual void unknownSlot14();
	virtual void unknownSlot15();
	virtual int getOwnerPlayerID();			// slot 16
	virtual unsigned char isVisible();		// slot 17
	virtual void unknownSlot18();

	unsigned char rva005C4B26();			// base visibility test

	unsigned char m_unk0x04[0xAC - 0x04];
	LivingWorldIconSubObjectTemplate *m_template;	// +0xAC
	unsigned char m_unk0xB0[0xBC - 0xB0];
};

// Double dispatch target of the sub-object table's slots 1 and 2.
class Visitor0056B984
{
public:
	virtual void unknownSlot0();
	virtual void unknownSlot1();
	virtual void unknownSlot2();
	virtual void unknownSlot3();
	virtual void visitSlot4(LivingWorldArmyIconSubObject *subObject);
	virtual void visitSlot5(LivingWorldArmyIconSubObject *subObject);
};

// Object supplied to the constructor and kept at +0xC4.
class LivingWorldArmyIconSource
{
public:
	virtual void unknownSlot0();
	virtual void unknownSlot1();
	virtual void unknownSlot2();
	virtual void unknownSlot3();
	virtual void unknownSlot4();
	virtual void unknownSlot5();
	virtual void unknownSlot6();
	virtual void unknownSlot7();
	virtual void unknownSlot8();
	virtual void unknownSlot9();
	virtual bool unknownSlot10();

	unsigned char m_unk0x04[0x38 - 0x04];
	LivingWorldArmy *m_army;				// +0x38
};

class LivingWorldArmyIconSubObject : public Rva005C41C9
{
public:
	int rva0056B88A();						// slot 16: owner of the source army
	unsigned char rva0056B89F();			// slot 17: visibility
	bool rva0056B8D7();						// slot 13
	void rva0056B8F4(unsigned int state);
	void rva0056B929(unsigned char flag);
	void rva0056B95E();
	void rva0056B984(Visitor0056B984 *visitor);	// slot 2
	void rva0056B993(Visitor0056B984 *visitor);	// slot 1

	int m_state;							// +0xBC, -1 until set
	unsigned char m_unk0xC0;				// +0xC0
	LivingWorldArmyIconSource *m_source;	// +0xC4
};

typedef char LivingWorldArmyIconSubObjectSizeCheck[sizeof(LivingWorldArmyIconSubObject) == 0xC8 ? 1 : -1];

// The ledger lists the slot 7 forwarder under its own placeholder owner.
class Rva0056B970 : public Rva005C41C9
{
public:
	void rva0056B970(unsigned int value);
};
