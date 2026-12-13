// UpgradeMaskType.h: the 1024-bit upgrade mask. SIZE 0x80. Not a BitFlags<N>:
// no name table or getSingleBitFromName reaches it; bits are UpgradeTemplate indices.
// Target facts (map names are ledger N: evidence; all three rows sit in map object
// "unknown", so nothing in src witnesses them yet):
// - ?clear@UpgradeMaskType@@QAEXXZ (RVA 0x001EAE86) is memset(this, 0, 0x80).
// - ?set@UpgradeMaskType@@QAEXI@Z (RVA 0x0033A7C1) ORs bit (i & 31) into word i >> 5.
// - RVA 0x001EAE6F (placeholder `clear80`) is the same memset returning this: the
//   default constructor UpgradeMuxData's constructor (0x0025342C) calls on +0 and +0x80.
// - The mangled names spell it a struct (`AAUUpgradeMaskType@@`), as in
//   getUpgradeActivationMasks(UpgradeMaskType &, UpgradeMaskType &) on every upgrade module.
// - INI: TriggeredBy/ConflictsWith go through RVA 0x0026F28B, which clears the mask and
//   sets UpgradeTemplate[+0x38] for each name (UpgradeCenter::findUpgrade).
#pragma once
#ifndef BFME2_UPGRADE_MASK_TYPE_H
#define BFME2_UPGRADE_MASK_TYPE_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"

class Xfer;

struct UpgradeMaskType
{
	UpgradeMaskType();							// RVA 0x001EAE6F
	UpgradeMaskType(const UpgradeMaskType &other);	// out of line in retail (a 0x80-byte copy)
	void clear();								// RVA 0x001EAE86
	void set(UnsignedInt bit);					// RVA 0x0033A7C1
	Bool test(UnsignedInt bit) const { return (m_bits[bit >> 5] & (1u << (bit & 31))) != 0; }
	// 0x00406F9C, ?rva00406F9C@Rva00406F9C@@QAE_NPBX@Z (the map spells it on an address-named class): true when this mask and the argument share a bit. SubObjectsUpgrade 0x004B4E56 calls it on Object +0x284 and Player +0x13C
	// 0x0033A453 (map ?rva0033A453@Rva0033A453@@QBE_NPBX0@Z): true when this mask holds every bit of `required` and shares no bit with `forbidden`, word by word.
	Bool satisfies(const UpgradeMaskType *required, const UpgradeMaskType *forbidden) const;
	Bool rva00406F9C(const UpgradeMaskType *other) const;
	// 0x002AA292 (map ?rva002AA292@Rva002AA292@@QBE_NPBH@Z, evidence=?:placeholder): true when every bit set in `other` is also set in this mask; UpgradeMux::wouldUpgrade 0x004CE2B0 calls it on the key mask for the "requires all" case
	Bool hasAllBitsOf(const UpgradeMaskType *other) const;
	Bool any() const
	{
		for (UnsignedInt i = 0; i < 0x20; ++i)
		{
			if (m_bits[i] != 0)
				return true;
		}
		return false;
	}
	// 0x004CE3B9 (map: ?rva004CE3B9@Rva004CE3B9@@QAEABVAsciiString@@XZ): the name of the lowest upgrade in the mask (found through TheUpgradeCenter->findUpgradeByMaskIndex), the empty string when none is set; UnpauseSpecialPowerUpgrade 0x004B555F tail-jumps to it with its TriggeredBy mask
	const AsciiString &getFirstUpgradeName() const;
	// 0x004B3FDC (map: ?notContains@Rva00406F9C@@QAEHPBX@Z): the negation of rva00406F9C on the same mask (ObjectCreationUpgrade.cpp's rows)
	Int hasNoBitsInCommon(const UpgradeMaskType *other) const;
	// 0x00291440 (map ?rva00291440@Rva00291440@@QAEXPAVSink00291440@@@Z): packs the bits into a 128-byte buffer and passes it to Xfer::XferRawBytes
	void xferBytes(Xfer *xfer) const;
	// 0x0040C58C: flips every bit of the mask
	void invert();
	// 0x0040C598: keeps only the bits that are also set in `other`
	void intersect(const UpgradeMaskType *other);
	// 0x0040C5B1: clears every bit that is set in `other`
	void subtract(const UpgradeMaskType *other);

	// 0x0028C557 (map: STLport's bitset<1024>::_M_do_or): ORs every word of `other` into this mask
	void orMask(const UpgradeMaskType &other);

	UnsignedInt m_bits[0x20];					// +0x0
};

// 0x0045F4C2 (map ?Rva0045F4C2NotEqual@@YA_NPBX0@Z, evidence=?:placeholder): true when the two masks differ in any word
Bool operator!=(const UpgradeMaskType &a, const UpgradeMaskType &b);
// SIZE 0x80
// True when both masks hold the same bits (a memcmp of the whole mask).
Bool operator==(const UpgradeMaskType &left, const UpgradeMaskType &right);
typedef char UpgradeMaskType_size[(sizeof(UpgradeMaskType) == 0x80) ? 1 : -1];

class INI;

// INI parser for an UpgradeMaskType field: clears the mask, then sets the bit of every named upgrade.
void Rva0026F28BParse(INI *ini, void *instance, void *store, const void *userData);

#endif
