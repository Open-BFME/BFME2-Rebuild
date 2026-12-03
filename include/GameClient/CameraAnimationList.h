#pragma once

#include "Common/DataChunk.h"
#include "GameClient/CameraAnimationPlayer.h"
#include <vector>

class LookAtCameraAnimation;
class FreeCameraAnimation;

class Rva003304A4AnimationVisitor
{
public:
	Rva003304A4AnimationVisitor() {}
	~Rva003304A4AnimationVisitor() {}
	virtual void visitLookAt(LookAtCameraAnimation *animation) {}
	virtual void visitTracked(LookAtCameraAnimation *animation) { visitLookAt(animation); }
	virtual void visitFree(FreeCameraAnimation *animation) {}
};

class Rva003304A4TypeTagWriter : public Rva003304A4AnimationVisitor
{
public:
	Rva003304A4TypeTagWriter(DataChunkOutput *output) : m_output(output) {}
	virtual void visitLookAt(LookAtCameraAnimation *animation) { m_output->writeInt('look'); }
	virtual void visitFree(FreeCameraAnimation *animation) { m_output->writeInt('free'); }

private:
	DataChunkOutput *m_output;
};

class Rva003304A4CameraAnimationList
{
public:
	void writeDataChunk(DataChunkOutput *output);

private:
	int m_reserved[4];
	std::vector<CameraAnimation *> m_animations;
};
