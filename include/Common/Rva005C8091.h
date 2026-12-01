#pragma once
// Accessors over a vector of seventy-two-byte records and a grid cell helper; owning types unknown.

struct Rva005C80D1Origin
{
	int m_unused[2];
	float x;
	float y;
};

struct Rva005C80D1Point
{
	float x;
	float y;
};

struct CellEntry
{
	char m_data[72];
};

class Rva005C8091DivAvgField
{
public:
	int get() const;

private:
	CellEntry *m_begin;
	CellEntry *m_end;
};

class Rva005C809DImulAddField
{
public:
	int get(int index) const;

private:
	CellEntry *m_begin;
};

class Rva005C80A9DivAvgField
{
public:
	int get() const;

private:
	CellEntry *m_begin;
	CellEntry *m_end;
	CellEntry *m_capacity;
};
