// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA0026E4A0_H
#define BFME2_RVA0026E4A0_H

class Rva0026E4A0
{
public:
	Rva0026E4A0 &set(Rva0026E4A0 *list);

private:
	Rva0026E4A0 *m_head;
	Rva0026E4A0 *m_prev;
	Rva0026E4A0 *m_list;
};

#endif
