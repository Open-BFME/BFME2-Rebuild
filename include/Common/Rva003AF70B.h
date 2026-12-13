#pragma once

class Rva003AF70B
{
public:
	Rva003AF70B(const Rva003AF70B &other);
	virtual Rva003AF70B *clone() const;

private:
	unsigned char m_state[0x24];
};
