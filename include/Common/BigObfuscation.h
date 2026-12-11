// BigObfuscation.h: the integer obfuscation layer the game engine object carries. A protection hook slot either
// receives each operation with a freshly keyed context or, when nothing is installed, the built-in fallback
// transform runs; the encoded integer keeps its value only in encoded form.
#pragma once
#ifndef BFME2_BIGOBFUSCATION_H
#define BFME2_BIGOBFUSCATION_H

#include <stddef.h>
#include "Common/GameType.h"

// The anti-tamper layer's hook slot: when the protection installs a function (or flags the slot), the integer codecs
// below route through it with a freshly keyed context; otherwise they use the built-in fallback transforms.
struct BigObfSlot
{
	Int (*function)(Int key0, Int key1, __int64 context);
	Int enabled;
	Int table[32];
	Int key0;
	Int key1;

	Bool installed() const { return function != NULL || enabled != 0; }
};
typedef char BigObfSlotKeyOffset[(offsetof(BigObfSlot, key0) == 0x88) ? 1 : -1];
extern BigObfSlot g_ObfSlot00DC22AC;

void Rva00229A18Pick(Int *seed, Int *multiplier);
void Rva00229A44Pick(Int *seed, Int *multiplier);
void Rva00229A70Pick(Int *seed, Int *multiplier);
void Rva00229A9CPick(Int *seed, Int *multiplier);
Int Rva002264B3Fallback(Int value, Int key);
Int Rva00226588Fallback(Int value, Int key);
Int Rva0022665EFallback(Int value, Int key);
Int Rva00226733Fallback(Int value, Int key);
Int Rva00077140(Int value, Int key);
Int Rva0022CB5CHook(Int value, Int key);
Int Rva0022CBB5Hook(Int value, Int key);
Int Rva0022CC0EHook(Int value, Int key);

// The keyed contexts the hooks hand to the protection layer: a seed, three key words and the two operands, chained
// through the picked multiplier.
struct Rva0022C6B6
{
	Rva0022C6B6 *rva0022C6B6(Int *first, Int *second);
	Int m_words[8];
};

struct Rva0022C743
{
	Rva0022C743 *rva0022C743(Int *first, Int *second);
	Int m_words[8];
};

struct Rva0022C7C9
{
	Rva0022C7C9 *rva0022C7C9(Int *first, Int *second);
	Int m_words[8];
};

struct Rva0022C856
{
	Rva0022C856 *rva0022C856(Int *first, Int *second);
	Int m_words[8];
};

// An integer kept in encoded form.
class Rva0022C682WordStore
{
public:
	Rva0022C682WordStore *initialize();

private:
	Int m_key;
	Int m_word;
};

// The stateless encode/decode pair.
class Rva0022CF6E
{
public:
	Int rva0022CF6E(Int value);
	Int rva0022CF9F(Int value);

	Int compare(Int left, Int right) const { return Rva00077140(left, right); }
	Int add(Int left, Int right) const { return Rva0022CBB5Hook(left, right); }
};

class Rva00077710Value
{
public:
	Rva00077710Value() {}

	Bool operator!=(const Rva00077710Value &other) const;
	Rva00077710Value operator+(const Rva00077710Value &other) const;
	void rva0022D189(Int value);
	Rva00077710Value &operator+=(const Rva00077710Value &other);
	Rva00077710Value *rva0022D834(Int mode, Int value, Int encoded);
	Rva00077710Value *rva0022D89D(Rva00077710Value &result);
	Rva00077710Value &rva0022D979(const Int &value);
	Int rva0022D98D();
	Rva00077710Value *rva0022D99A(Rva00077710Value &result, Int);

private:
	explicit Rva00077710Value(Int encoded) : m_encoded(encoded) {}

	Rva0022CF6E m_codec;
	Int m_encoded;
};

typedef char EncodedValueSizeCheck[(sizeof(Rva00077710Value) == 8) ? 1 : -1];

#endif
