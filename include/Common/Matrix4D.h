// Matrix4D.h: SAGE's 4x4 float matrix, sixteen floats in row-major order.
// Target facts: the retail constructor (_N) fills the identity when its flag is
// set and leaves the storage untouched otherwise.
#pragma once
#ifndef BFME2_MATRIX4D_H
#define BFME2_MATRIX4D_H

class Coord3D;

class Matrix4D
{
public:
	Matrix4D(bool identity);
	float Determinant() const;
	float Inverse();

	Matrix4D &SetIdentity();
	Matrix4D &Transpose();
	Matrix4D &operator+=(const Matrix4D &rhs);
	Matrix4D &operator-=(const Matrix4D &rhs);
	Matrix4D &operator*=(float scalar);
	Matrix4D &operator/=(float scalar);
	Coord3D &TransformCoord(const Coord3D &source, Coord3D &result);
	Coord3D &RotateCoord(const Coord3D &source, Coord3D &result);
	Matrix4D &Multiply(const Matrix4D &a, const Matrix4D &b);
	bool IsExactlyEqualTo(const Matrix4D &that);

	Coord3D &GetXVector(Coord3D &result) const;
	Coord3D &GetYVector(Coord3D &result) const;
	Coord3D &GetZVector(Coord3D &result) const;

	float m[4][4];	// 0x00
};
// SIZE 0x40
typedef char Matrix4DSize[(sizeof(Matrix4D) == 0x40) ? 1 : -1];

#endif
