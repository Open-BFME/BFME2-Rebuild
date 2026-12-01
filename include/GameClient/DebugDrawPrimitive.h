#pragma once

#include "WWMath/Matrix3D.h"

// One debug-draw primitive (line, box, sphere ...) handed to the renderer.
class Rva000748F6 {
public:
  int m_kind;
  Matrix3D m_transform;
  int m_color;
  unsigned char m_solid;
};
