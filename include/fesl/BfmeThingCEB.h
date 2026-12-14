#pragma once

class BfmeThingCEB
{
public:
	void bfmeGoCEB(const char *text, int value);

private:
	char m_reserved[144];
	char m_text[64];
	int m_reservedValue;
	int m_value;
};
