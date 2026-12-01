#pragma once

struct BfmeE12
{
	float m_unused;
	float m_key;
};

struct BfmeCopyRecord8
{
	float m_unused;
	float m_key;
};

struct BfmeE12Cmp00422291
{
	bool operator()(const BfmeE12 &lhs, const BfmeE12 &rhs) const;
};

struct BfmeCopyRecord8CmpDescending
{
	bool operator()(const BfmeCopyRecord8 &lhs, const BfmeCopyRecord8 &rhs) const;
};
