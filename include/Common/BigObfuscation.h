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

// The online login screen's copy of the layer: three hook slots, each keyed by its own fallback table, guard the
// lengths and indices the screen checks while the player types an account.
extern BigObfSlot g_ObfSlot00DC28BC;
extern BigObfSlot g_ObfSlot00DC2D48;
extern BigObfSlot g_ObfSlot00DC4B98;

void Rva0056ECAEPick(Int *seed, Int *multiplier);
void Rva0056ECDAPick(Int *seed, Int *multiplier);
void Rva0056ED06Pick(Int *seed, Int *multiplier);
void Rva0056ED34Pick(Int *seed, Int *multiplier);
void Rva0056ED60Pick(Int *seed, Int *multiplier);
void Rva0056ED8CPick(Int *seed, Int *multiplier);
void Rva0056EDBAPick(Int *seed, Int *multiplier);
void Rva0056EDE8Pick(Int *seed, Int *multiplier);
UnsignedInt Rva0056DE2BFallback(UnsignedInt value, UnsignedInt key);
UnsignedInt Rva0056DF04Fallback(UnsignedInt value, UnsignedInt key);
Int Rva0056DFD9Fallback(Int value, Int key);
Int Rva0056E0AEFallback(Int value, Int key);
Int Rva0056E187Fallback(Int value, Int key);
Int Rva0056E261Fallback(Int value, Int key);
Int Rva0056E336Fallback(Int value, Int key);
Int Rva0056E40CFallback(Int value, Int key);
Int Rva0056E4E2Fallback(Int value, Int key);
Int Rva0056E5BCFallback(Int value, Int key);
UnsignedInt bfmeHash0002BB70(UnsignedInt value, UnsignedInt key);
UnsignedInt bfmeHash00013412(UnsignedInt value, UnsignedInt key);
Int Rva0056F5DEHook(Int value, Int key);
Int Rva0056F637Hook(Int value, Int key);
Int Rva0056F690Hook(Int value, Int key);
Int Rva0056F6E9Hook(Int value, Int key);
Int Rva0056F742Hook(Int value, Int key);
Int Rva0056F79BHook(Int value, Int key);
Int Rva0056F7F4Hook(Int value, Int key);
Int Rva0056F84DHook(Int value, Int key);

// The keyed contexts the login hooks hand to the protection layer, one keying per hook.
struct BigObfLoginContext
{
	BigObfLoginContext *rva0056EED8(UnsignedInt *first, UnsignedInt *second);
	BigObfLoginContext *rva0056EF65(UnsignedInt *first, UnsignedInt *second);
	BigObfLoginContext *rva0056EFF2(Int *first, Int *second);
	BigObfLoginContext *rva0056F07F(Int *first, Int *second);
	BigObfLoginContext *rva0056F10C(Int *first, Int *second);
	BigObfLoginContext *rva0056F192(Int *first, Int *second);
	BigObfLoginContext *rva0056F21F(Int *first, Int *second);
	BigObfLoginContext *rva0056F2A5(Int *first, Int *second);
	BigObfLoginContext *rva0056F32B(Int *first, Int *second);
	BigObfLoginContext *rva0056F3B1(Int *first, Int *second);
	Int m_words[8];
};

// The encoded length of the e-mail address being typed (a short kept through the first login slot).
class Gen_0054EC50
{
public:
	Bool bfmeDiffers(const Gen_0054EC50 &other) const;
	Int rva0056FA94(Short value);
	void rva0056FCDB(Short value);
	Gen_0054EC50 &rva0056FD88(Int mode, Short value, Int encoded);
	Gen_0054EC50 *rva00570405(const Short &value);

private:
	Int m_key;
	Int m_encoded;
};

// The encoded index of the nickname character being checked (an int kept through the second login slot).
class Gen_0054EC80
{
public:
	Gen_0054EC80() {}

	Bool bfmeDiffers(const Gen_0054EC80 &other) const;
	Gen_0054EC80 operator+(const Gen_0054EC80 &other) const;
	Int rva0056FAC4(Int value);
	Int rva0056FAF9(Int value);
	Gen_0054EC80 &operator+=(const Gen_0054EC80 &other);
	void rva0056FD14(Int value);
	Int rva0056FD7B();
	Gen_0054EC80 &rva0056FDB1(Int mode, Int value, Int encoded);
	Gen_0054EC80 *rva0057041B(const Int &value);
	Gen_0054EC80 *rva0057042F(Gen_0054EC80 &result);

private:
	explicit Gen_0054EC80(Int encoded) : m_encoded(encoded) {}

	Int m_key;
	Int m_encoded;
};

// The encoded length of a login field (kept through the third login slot as an int or as a short).
class LoginFieldLength
{
public:
	Bool rva0056FA50(const LoginFieldLength &other) const;
	Bool rva0056FA72(const LoginFieldLength &other) const;
	Int rva0056FAD6(Int value);
	Int rva0056FAE8(Short value);
	void rva0056FD2D(Int value);
	void rva0056FD46(Short value);
	LoginFieldLength &rva0056FDDA(Int mode, Int value, Int encoded);
	LoginFieldLength &rva0056FE03(Int mode, Short value, Int encoded);
	LoginFieldLength *rva00570455(const Int &value);
	LoginFieldLength *rva00570469(const Short &value);

private:
	Int m_key;
	Int m_encoded;
};

#endif
