#pragma once

struct PairRva003C5E10PairAssign
{
	int first;
	int second;
};

class Rva003C5E10PairAssign
{
public:
	void set(const PairRva003C5E10PairAssign &source);
private:
	char m_unk0x00[0x10];
	int m_first; // +0x10
	int m_second; // +0x14
};
