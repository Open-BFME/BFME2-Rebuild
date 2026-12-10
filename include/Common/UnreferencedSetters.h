#pragma once
// Nothing in retail calls or references these three setters, so their owning classes cannot be
// identified; each class models only the member slot its setter writes and keeps its ledger name.
struct Rva0031ED01Words
{
	int first;
	int second;
};

class Rva0031ED01
{
public:
	void rva0031ED01(Rva0031ED01Words words);

private:
	int m_unknown[6];
	Rva0031ED01Words m_words;
};

class Rva0031ED12DwordSlot
{
public:
	void set(int value);

private:
	int m_unknown[139];
	int m_value;
};

class Rva0031ED1FDwordSlot
{
public:
	void set(int value);

private:
	int m_unknown[155];
	int m_value;
};
