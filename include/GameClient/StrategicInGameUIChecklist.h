#pragma once

#include "Apt/AptRef.h"

namespace StrategicInGameUI
{
class ChecklistItem : public AptRefTarget
{
public:
	class Impl;
	Impl *m_impl;
};

struct ChecklistItemRef
{
	ChecklistItem *m_ptr;
};

class Checklist
{
public:
	class Impl
	{
	public:
		void AddItem(const ChecklistItemRef &item, ChecklistItem::Impl *itemImpl);
	};

	virtual ~Checklist();
	void AddItem(const ChecklistItemRef &item);

	Impl *m_impl;
};
}
