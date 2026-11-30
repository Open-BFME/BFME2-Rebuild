// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once

#include "Common/SubsystemInterface.h"
#include "WW3D2/SceneClass.h"

class RTS2DScene : public SimpleSceneClass, public SubsystemInterface
{
public:
	RTS2DScene();
	virtual ~RTS2DScene();

	virtual void Customized_Render(RenderInfoClass &rinfo);
	virtual void init() {}
	virtual void reset() {}
	virtual void update() {}
	virtual void draw();

	void doRender(CameraClass *camera);

protected:
	RenderObjClass *m_status;
	CameraClass *m_camera;
};
