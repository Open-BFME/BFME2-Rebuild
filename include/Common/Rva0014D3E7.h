// Rva0014D3E7.h: small setter owners from the shader parameter source code.
// Original names not recovered.
#pragma once
#ifndef BFME2_RVA0014D3E7_H
#define BFME2_RVA0014D3E7_H

#include "Common/GameType.h"

struct ShaderParameterTriple
{
	Int m_unknown[4];
	Int m_first;
	Int m_second;
	Int m_third;

	void set(Int first, Int second, Int third)
	{
		m_first = first;
		m_second = second;
		m_third = third;
	}
};

class Rva0014D3E7
{
public:
	void rva0014D3E7(Int first, Int second, Int third);

private:
	Int m_unknown[46];
	ShaderParameterTriple m_triple;
};

class Rva0014D405
{
public:
	void rva0014D405();

private:
	Int m_unknown[46];
	ShaderParameterTriple m_triple;
};

class Rva0014D417
{
public:
	void rva0014D417(Int value);

private:
	Int m_unknown[52];
	Int m_hasValue;
	Int m_value;
};

class Rva0014D431
{
public:
	void rva0014D431();

private:
	Int m_unknown[52];
	Int m_hasValue;
	Int m_value;
};

#endif
