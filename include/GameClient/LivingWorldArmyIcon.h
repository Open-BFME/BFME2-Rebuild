#pragma once

class LivingWorldArmyIcon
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
	virtual void setFlag(unsigned char flag, int value);
	void rva003FDE1A(int value);
	void rva003FDE8C(unsigned char value);
	void setInverted(bool value, int arg);
	unsigned char getByteField() const;
	bool isByteFieldZero() const;

private:
	unsigned char m_unk0x04[0x24];
	unsigned char m_byteField;
};
