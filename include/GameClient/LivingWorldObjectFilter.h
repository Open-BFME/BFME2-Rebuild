#pragma once

// Candidate test handed to the living-world object search; slot 0 is the
// deleting destructor and slot 1 is pure in the base table at 0x007FE4EC.
class Rva002BED74
{
public:
	virtual ~Rva002BED74() {}
	virtual bool accept(int object) = 0;
};

// Search filter that keeps a copy of the caller's two filter words. Its
// table at 0x00874DFC forwards slot 1 to the words embedded at +0x04.
class Rva005CBACC : public Rva002BED74
{
public:
	Rva005CBACC(const int *filter)
	{
		m_filter[0] = filter[0];
		m_filter[1] = filter[1];
	}
	virtual bool accept(int object);

private:
	int m_filter[2];	// +0x04
};

class Rva005CBB0A
{
public:
	void *rva005CBB0A(void *point, const int *filter);	// 0x005CBB0A
	void *rva002BFDE6(void *point, void *filter);	// 0x002BFDE6, tests each object through the filter
};
