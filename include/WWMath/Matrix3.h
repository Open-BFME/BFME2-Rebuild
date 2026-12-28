// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Matrix3.h: WWMath's 3x3 rotation matrix (WWVegas/WWMath/matrix3.h): three row vectors.
// Target facts (retail game.dat): SIZE 0x24, rows of three floats (Vector3), row-major; Matrix3D::Set_Rotation
// 0x00711EF0 copies the nine floats into the left 3x3 block of a Matrix3D (skipping its translation column)
// and Matrix3D::Set 0x00711E70 additionally stores the position vector into that column. The map spells the
// class `Matrix3` in these rows and `Matrix3x3` (WWMath/Matrix3x3.h) in matrix3.cpp's.
#pragma once
#ifndef BFME2_MATRIX3_H
#define BFME2_MATRIX3_H

#include "WWMath/Vector3.h"

class Matrix3D;
class Quaternion;
class OBBoxIntersectionTestClass;

class Matrix3
{
public:
	static const Matrix3 Identity;		// ledger name, not confirmed

	Matrix3();
	Matrix3(const Matrix3 &m);
	explicit Matrix3(const Matrix3D &m);								// 0x00716890
	// Zero Hour's explicit identity constructor (OBBoxClass(center, extent) 0x000B29D3 builds its basis with it).
	explicit Matrix3(bool identity);
	// Zero Hour's constructor from three rows (Transpose builds its result through it).
	__forceinline Matrix3(const Vector3 &r0, const Vector3 &r1, const Vector3 &r2)
	{
		Row[0] = r0;
		Row[1] = r1;
		Row[2] = r2;
	}

	Matrix3(float m11, float m12, float m13, float m21, float m22, float m23, float m31, float m32, float m33);

	Matrix3 &operator=(const Matrix3 &m);
	Matrix3 &operator=(const Matrix3D &m);

	void Make_Identity(void);
	int Is_Orthogonal(void) const;								// 0x00716F30
	void Re_Orthogonalize(void);								// 0x00717110
	void Set(const Quaternion &q);

	// evidence: retail 0x003F962F expands it in place twice.
	__forceinline void Rotate_Y(float theta);
	void Rotate_Y(float s, float c);

	Matrix3 Transpose(void) const
	{
		return Matrix3(
			Vector3(Row[0][0], Row[1][0], Row[2][0]),
			Vector3(Row[0][1], Row[1][1], Row[2][1]),
			Vector3(Row[0][2], Row[1][2], Row[2][2])
		);
	}
	void Rotate_AABox_Extent(const Vector3 &extent, Vector3 *set_extent);			// 0x00149310 (pushes an axis-aligned box's extent through the absolute-value matrix)
	void Set(const Matrix3D &m);								// 0x007168F0 (the rotation part of a transform: OBBoxRenderObjClass::update_cached_box 0x001758C0)

	// Zero Hour's out-of-line Multiply(Matrix3D, Matrix3x3): OBBoxClass::Transform 0x000B2A4C calls it.
	static void Multiply(const Matrix3D &a, const Matrix3 &b, Matrix3 *res);			// 0x00716A20
	static void Multiply(const Matrix3 &a, const Matrix3D &b, Matrix3 *res);			// 0x00716BB0

	static void Multiply(const Matrix3 &a, const Matrix3 &b, Matrix3 *res);			// 0x00716D40

	// WWMath's point rotations; the output may alias the input (retail copies the input first then).
	static void Rotate_Vector(const Matrix3 &A, const Vector3 &in, Vector3 *out);			// 0x00714C00
	static void Transpose_Rotate_Vector(const Matrix3 &A, const Vector3 &in, Vector3 *out);	// 0x00714CC0

	__forceinline Vector3 &operator[](int i) { return Row[i]; }
	__forceinline const Vector3 &operator[](int i) const { return Row[i]; }

private:
	friend class OBBoxIntersectionTestClass;
	// Zero Hour uses WWINLINE for Rotate_AABox_Extent. Plain inline on cf353786e5
	// loses the retained 0x00149310 body.
	// evidence: retail 0x00149310 emits the projection directly and 0x001493F0 expands it in place.
	__forceinline void Rotate_Extent(const Vector3 &extent, Vector3 *set_extent)
	{
		for (int i = 0; i < 3; i++) {
			(*set_extent)[i] = 0.0f;
			for (int j = 0; j < 3; j++) {
				(*set_extent)[i] += WWMath::Fabs(Row[i][j] * extent[j]);
			}
		}
	}

	void Assign_Rotation(const Matrix3D &m);

	Vector3 Row[3];		// +0x00
};
// SIZE 0x24

// Defined after the class: with bodies inside it the compiler emits the functions that use them at the end of the
// object (Create_Z_Rotation_Matrix3 in LivingWorldEyeTower.cpp). Zero Hour has only the default one inside.
// evidence: retail 0x003F946D, 0x003F94DE and 0x003F962F expand it in place.
__forceinline Matrix3::Matrix3()
{
}

// evidence: retail 0x003F946D and 0x003F94DE fill the caller's result object directly.
__forceinline Matrix3::Matrix3(const Matrix3 &m)
{
	Row[0] = m.Row[0]; Row[1] = m.Row[1]; Row[2] = m.Row[2];
}

// evidence: retail 0x003F962F and 0x000B29D3 build the identity in place.
__forceinline Matrix3::Matrix3(bool identity)
{
	if (identity) {
		Row[0].Set(1.0, 0.0, 0.0);
		Row[1].Set(0.0, 1.0, 0.0);
		Row[2].Set(0.0, 0.0, 1.0);
	}
}

// evidence: retail 0x003F962F copies the identity matrix in place.
__forceinline Matrix3 &Matrix3::operator=(const Matrix3 &m)
{
	Row[0] = m.Row[0]; Row[1] = m.Row[1]; Row[2] = m.Row[2];
	return *this;
}

// evidence: retail 0x003F94DE and 0x003F962F expand it in place.
__forceinline Matrix3 Create_Z_Rotation_Matrix3(float s, float c);
// evidence: retail 0x003F962F expands it in place twice.
__forceinline Matrix3 Create_Z_Rotation_Matrix3(float rad);

// Matrix times column vector (0x00713F50).
Vector3 operator*(const Matrix3 &A, const Vector3 &v);

#endif
