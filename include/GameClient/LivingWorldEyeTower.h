// LivingWorldEyeTower.h: the tower's eye on the living world map. The pupil looks at a spot which wanders
// between the points of the map; a decal marks the spot.
#pragma once
#ifndef BFME2_LIVINGWORLDEYETOWER_H
#define BFME2_LIVINGWORLDEYETOWER_H

#include "Common/AsciiString.h"
#include "Common/Coord2D.h"
#include "Common/Coord3D.h"
#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/Vector.h"

class LivingWorldVisual;
class Matrix3;

class LivingWorldEyeTower : public Snapshot
{
public:
	LivingWorldEyeTower();
	virtual ~LivingWorldEyeTower();

	void rva003F92DA();	// looks the four visuals up by name
	void rva003F934B();	// forgets them

protected:
	virtual void loadPostProcess() {}	// Snapshot slot 1: retail's function returns at once
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

private:
	enum State
	{
		STATE_MOVING,
		STATE_WAITING
	};

	void GrabVisualObject(LivingWorldVisual **visual, const AsciiString *name);
	void rva003F935A(LivingWorldVisual *visual, const Matrix3 &rotation);	// turns the visual
	void rva003F936E(LivingWorldVisual *visual, const Coord3D *position);	// moves the visual, but keeps its height
	void rva003F962F();	// turns the two beams towards each other
	void processFrame();

	AsciiString m_pupilAnimObject;	// +0x04
	AsciiString m_pupilBeamAnimObject;	// +0x08
	AsciiString m_eyeDecalAnimObject;	// +0x0C
	AsciiString m_eyeDecalBeamAnimObject;	// +0x10
	LivingWorldVisual *m_pupil;	// +0x14
	LivingWorldVisual *m_pupilBeam;	// +0x18
	LivingWorldVisual *m_eyeDecal;	// +0x1C
	LivingWorldVisual *m_eyeDecalBeam;	// +0x20
	Coord3D m_decalPosition;	// +0x24
	Coord3D m_pupilPosition;	// +0x30
	std::vector<Coord2D> m_points;	// +0x3C
	State m_state;	// +0x48
	Coord2D m_destination;	// +0x4C
	Coord2D m_origin;	// +0x54
	Coord2D m_position;	// +0x5C
	Real m_moveRate;	// +0x64 per frame
	Real m_moveProgress;	// +0x68
	Real m_waitRate;	// +0x6C per frame
	Real m_waitProgress;	// +0x70
};
typedef char LivingWorldEyeTowerSize[(sizeof(LivingWorldEyeTower) == 0x74) ? 1 : -1];

#endif
