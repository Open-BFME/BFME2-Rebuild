#pragma once
#include "Common/GameMessageTranslator.h"

struct ICoord2D;
struct IRegion2D;

class UserInputTranslator : public GameMessageTranslator
{
public:
	virtual GameMessageDisposition translateGameMessage(const GameMessage *message);
	virtual int OnMouseMove(const ICoord2D &position, int modifiers);
	virtual int OnRawMouseLeftButtonDown(const ICoord2D &position, int modifiers, int button);
	virtual int OnRawMouseLeftDoubleClick(const ICoord2D &position, int modifiers, int button);
	virtual int OnRawMouseLeftButtonUp(const ICoord2D &position, int modifiers, int button);
	virtual int OnRawMouseLeftDrag(const ICoord2D &start, const ICoord2D &end, int modifiers);
	virtual int OnRawMouseMiddleClick(const ICoord2D &position, int modifiers, int button);
	virtual int OnRawMouseMiddleButtonDown(const ICoord2D &position, int modifiers, int button);
	virtual int OnRawMouseMiddleDoubleClick(const ICoord2D &position, int modifiers, int button);
	virtual int OnRawMouseMiddleButtonUp(const ICoord2D &position, int modifiers, int button);
	virtual int OnRawMouseMiddleDrag(const ICoord2D &start, const ICoord2D &end, int modifiers);
	virtual int OnRawMouseRightButtonDown(const ICoord2D &position, int modifiers, int button);
	virtual int OnRawMouseRightDoubleClick(const ICoord2D &position, int modifiers, int button);
	virtual int OnRawMouseRightButtonUp(const ICoord2D &position, int modifiers, int button);
	virtual int OnRawMouseRightDrag(const ICoord2D &start, const ICoord2D &end, int modifiers);
	virtual int OnRawMouseRightClick(const ICoord2D &position, int modifiers, int button);
	virtual int OnMouseWheel(const ICoord2D &position, int modifiers, int delta);
	virtual int OnMouseLeftClick(const IRegion2D &region, int modifiers);
	virtual int OnMouseLeftDoubleClick(const IRegion2D &region, int modifiers);
	virtual int OnMouseMiddleClick(const IRegion2D &region, int modifiers);
	virtual int OnMouseMiddleDoubleClick(const IRegion2D &region, int modifiers);
	virtual int OnMouseRightClick(const IRegion2D &region, int modifiers);
	virtual int OnMouseRightDoubleClick(const IRegion2D &region, int modifiers);
	virtual int OnKeyDown(int key, int modifiers);
	virtual int OnKeyUp(int key, int modifiers);
};
