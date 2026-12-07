// FunctionCurve.h: piecewise cubic function curves built from INI "Key" lines.
// Target facts: keys are 16 bytes {time, value, in tangent, out tangent} held in
// a time-sorted vector at +0x08 of the curve; the curve caches the span last
// evaluated at +0x18 and its four cubic coefficients at +0x1C.
#pragma once
#ifndef BFME2_FUNCTIONCURVE_H
#define BFME2_FUNCTIONCURVE_H

class INI;

struct FunctionCurveKeyValues
{
	float m_value;
	float m_inTangent;
	float m_outTangent;
};

// SIZE 0x10
struct Rva00504830Item
{
	float m_time;
	FunctionCurveKeyValues m_values;
};

struct Rva00504AB4Key : public Rva00504830Item
{
};

struct Rva0050471FPair : public Rva00504830Item
{
};

struct Rva0050471FBlock : public FunctionCurveKeyValues
{
};

struct Rva005047A0Iterator
{
	Rva00504830Item *m_current;
};

Rva00504830Item *__upper_bound(Rva00504830Item *first, Rva00504830Item *last,
	const float *time, unsigned char compare, int distanceType);
Rva00504830Item *__lower_bound(Rva00504830Item *first, Rva00504830Item *last,
	const float *time, unsigned char compare, int distanceType);
Rva00504830Item *Rva005048F9Forward(Rva00504830Item *first, Rva00504830Item *last,
	const float *time, unsigned char compare);
Rva00504830Item *Rva00504914Forward(Rva00504830Item *first, Rva00504830Item *last,
	const float *time, unsigned char compare);

struct FunctionCurveKeyStorage
{
	Rva00504AB4Key *m_begin;
	Rva00504AB4Key *m_end;
	Rva00504AB4Key *m_capacityEnd;
};

struct FunctionCurveKeySelector
{
	unsigned char m_selector;
};

struct FunctionCurveKeyCompare
{
	unsigned char m_compare;
};

// The sorted key vector: storage followed by its stateless key helpers.
class Rva005049A4KeyRange : public FunctionCurveKeyStorage,
	public FunctionCurveKeySelector, public FunctionCurveKeyCompare
{
public:
	Rva00504AB4Key *rva005049A4(const float &time) const;
};

class FCurve
{
public:
	float eval(float time) const;
	float operator()(float time);

	int m_preExtrapolation;
	int m_postExtrapolation;
	Rva005049A4KeyRange m_keys;
	mutable Rva00504AB4Key *m_cachedKey;
	mutable float m_coefficients[4];
};

class Rva00504EADCurve : public FCurve
{
public:
	bool set(float time, float value, float inTangent, float outTangent);
};

// Accumulates parsed keys so a missing tangent can default to the chord slope
// once the neighbouring key is known.
class Rva00504F09FunctionCurve
{
public:
	void addKey(float time, float value, const float *inTangent, const float *outTangent);

	Rva00504EADCurve *m_curve;
	bool m_isFirstKey;
	float m_time;
	float m_value;
	float m_inTangent;
	float m_outTangent;
	bool m_hasInTangent;
	bool m_hasOutTangent;
};

class Rva0006AF00FunctionCurve : public Rva00504EADCurve
{
public:
	static void parseKey(INI *ini, void *instance, void *store, const void *userData);
};

#endif
