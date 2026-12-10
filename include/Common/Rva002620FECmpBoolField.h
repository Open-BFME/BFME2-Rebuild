// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA002620FECMPBOOLFIELD_H
#define BFME2_RVA002620FECMPBOOLFIELD_H

class Rva002620FECmpBoolField
{
public:
	bool get() const;

private:
	int m_value;
};

#endif
