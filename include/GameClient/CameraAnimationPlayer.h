// CameraAnimationPlayer.h: plays a camera animation back for a W3DView and notifies its listeners.
// Target facts: the player is 32 bytes (vptr, the listener list, the animation, the playback time, the playing flag);
// its table holds the deleting destructor, update and evaluate. The listener list is the shared 16-byte list whose
// iteration index is held by a LatchRestore<unsigned int> while it notifies.
#pragma once
#ifndef BFME2_CAMERAANIMATIONPLAYER_H
#define BFME2_CAMERAANIMATIONPLAYER_H

#include "Common/GameType.h"

class CameraAnimationPlayer;

class Rva003304A4AnimationVisitor;
class DataChunkInput;
class DataChunkOutput;
struct DataChunkInfo;
struct Rva00540888Transform;

// The camera path a W3DView plays back; slot 3 poses the camera for a playback time.
class CameraAnimation
{
public:
	virtual void acceptConst(Rva003304A4AnimationVisitor *visitor) const = 0;
	virtual void accept(Rva003304A4AnimationVisitor *visitor) = 0;
	virtual CameraAnimation *clone() const = 0;
	virtual void evaluate(const Real &time, Int target) = 0;
	virtual Bool readDataChunk(DataChunkInput *input, DataChunkInfo *info) = 0;
	virtual void writeDataChunk(DataChunkOutput *output) = 0;
	virtual ~CameraAnimation() {}

	unsigned char m_unk0x04[0x18];
	Int m_duration;							// +0x1C
};

class CameraAnimationListener
{
public:
	virtual void onStopped(CameraAnimationPlayer *player);		// slot 0
	virtual void onTimeChanged(CameraAnimationPlayer *player);	// slot 1
	virtual void onStarted(CameraAnimationPlayer *player);		// slot 2
};

struct CameraAnimationNotifyCall
{
	void (CameraAnimationListener::*notify)(CameraAnimationPlayer *);
	CameraAnimationPlayer *arg;
};

struct CameraAnimationListenerList
{
	void apply(const CameraAnimationNotifyCall &call);
	void forEach(void (CameraAnimationListener::*notify)(CameraAnimationPlayer *), CameraAnimationPlayer *arg);

	CameraAnimationListener **m_items;
	CameraAnimationListener **m_end;
	CameraAnimationListener **m_cap;
	UnsignedInt m_index;
};

class CameraAnimationPlayer
{
public:
	CameraAnimationPlayer(CameraAnimation *animation);
	virtual ~CameraAnimationPlayer();
	virtual void update(Real elapsed);
	virtual void evaluate(Int target);

	void start();
	void stop();
	void setTime(const Real &time);

	CameraAnimationListenerList m_listeners;	// +0x04
	CameraAnimation *m_animation;				// +0x14
	Real m_time;								// +0x18
	Bool m_playing;								// +0x1C
};

#endif
