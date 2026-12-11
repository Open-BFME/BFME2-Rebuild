#pragma once

class BfmeThingBZD
{
public:
	void bfmeGoBZD(const char *text, int value);

private:
	char m_reserved[80];
	char m_text[64];
	char m_reservedText[64];
	int m_value;
};
