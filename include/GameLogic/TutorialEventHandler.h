#pragma once

#include "Common/GameType.h"

class TutorialEventHandler
{
public:
	virtual ~TutorialEventHandler();
	virtual Int onEvent1(Int a) = 0;
	virtual Int onEvent2(Int a) = 0;
	virtual Int onEvent3(Int a, Int b) = 0;
	virtual Int onEvent4(Int a, Int b) = 0;
	virtual Int onEvent5(Int a) = 0;
	virtual Int onEvent6(Int a) = 0;
	virtual Int onEvent7(Int a) = 0;
	virtual Int onEvent8(Int a) = 0;
	virtual Int onEvent9(Int a, Int b) = 0;
	virtual Int onEvent10(Int a, Int b) = 0;
	virtual Int onEvent11(Int a, Int b) = 0;
	virtual Int onEvent12(Int a) = 0;
	virtual Int onEvent13() = 0;
	virtual Int onEvent14(Int a) = 0;
};

class TutorialEventHandlerProxy : public TutorialEventHandler
{
public:
	virtual Int onEvent1(Int a);
	virtual Int onEvent2(Int a);
	virtual Int onEvent3(Int a, Int b);
	virtual Int onEvent4(Int a, Int b);
	virtual Int onEvent5(Int a);
	virtual Int onEvent6(Int a);
	virtual Int onEvent7(Int a);
	virtual Int onEvent8(Int a);
	virtual Int onEvent9(Int a, Int b);
	virtual Int onEvent10(Int a, Int b);
	virtual Int onEvent11(Int a, Int b);
	virtual Int onEvent12(Int a);
	virtual Int onEvent13();
	virtual Int onEvent14(Int a);

private:
	Int m_reserved[4];
	TutorialEventHandler *m_handler;
};
