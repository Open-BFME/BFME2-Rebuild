// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0073B4B0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0073B4B0 size=42 name=?BFMEComputeCRC@@YAIPBEII@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int BFMEComputeCRC(const unsigned char *data, unsigned int length, unsigned int seed)
{
	unsigned int crc = seed;
	if (data)
	{
		for (unsigned int i = 0; i < length; ++i)
		{
			unsigned int high = crc >> 31;
			crc <<= 1;
			crc += *data++;
			crc += high;
		}
	}
	return crc;
}
