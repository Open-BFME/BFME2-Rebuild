// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00559A11 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameNetwork/RankPointValue.h"

// FUNCTION: BFME2 0x00559A11 size=101 name=?rva00559A11@Rva00559A11@@QAEPAV1@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00559A76 size=75 name=?rva00559A76@Rva00559AC1@@QAEPAV1@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Rva00559AC1 *Rva00559AC1::rva00559A76(Int dummy)
{
	m_vals[0] = -1;
	m_vals[1] = 0;
	m_vals[10] = 1500;
	m_vals[9] = 800;
	m_vals[8] = 500;
	m_vals[7] = 300;
	m_vals[6] = 150;
	m_vals[5] = 50;
	m_vals[4] = 30;
	m_vals[3] = 10;
	m_vals[2] = 5;
	return this;
}

// FUNCTION: BFME2 0x00559AC1 size=27 name=?rva00559AC1@Rva00559AC1@@QAEHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Int Rva00559AC1::rva00559AC1(Int points)
{
	for (Int i = 1; i < 11; ++i) {
		if (m_vals[i] > points)
			return i - 1;
	}
	return 10;
}

// FUNCTION: BFME2 0x00559ADC size=29 name=?rva00559ADC@Rva00559AC1@@QAEHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Int Rva00559AC1::rva00559ADC(Int points)
{
	Int rank = rva00559AC1(points);
	if (rank >= 10)
		return 0;
	return m_vals[rank + 1] - points;
}

// FUNCTION: BFME2 0x00559AF9 size=82 name=?PercentDoneUntilNextRank@Rva00559AC1@@QAEMH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Real Rva00559AC1::PercentDoneUntilNextRank(Int points)
{
	Int rank = rva00559AC1(points);
	if (rank == 0)
		return 0.0f;
	if (rank >= 10)
		return 0.0f;
	Real start = m_vals[rank];
	Real range = m_vals[rank + 1] - start;
	if (range < 0.0001f)
		return 0.0f;
	return (points - start) / range;
}
