#pragma once
class Vector2;
class Vector3;

union StridedCursor
{
	char *bytes;
	int *word;
	float *real;
	Vector2 *pair;
	Vector3 *vec3;
};
