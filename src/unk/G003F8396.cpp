// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003F8396 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Apt/AptRef.h"
// FUNCTION: BFME2 0x003F8396 size=31 name=?set@Rva002BED91@@QAEXPAUTargetRef00217D4C@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
template <class T>
void AptRef<T>::set(T *ptr)
{
	if (ptr != m_ptr)
	{
		clear();
		m_ptr = ptr;
		if (ptr)
			++ptr->m_refCount;
	}
}
template void AptRef<AptRefTarget>::set(AptRefTarget *ptr);
// FUNCTION: BFME2 0x003F83B5 size=36 name=?rva003F83B5@Rva003F83B5@@QAE?AVUnicodeString@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
