#pragma once

class Rva0006E2B5ByteSlot
{
public:
	void set(unsigned char value);

private:
	unsigned char m_pad[0x25C];
	unsigned char m_value;
};
