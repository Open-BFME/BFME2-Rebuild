// The custom Apt color picker interface and its registration index.
#pragma once
#include <stddef.h>
class AsciiString;

class AptColorPicker {
public:
  virtual ~AptColorPicker();
  virtual void Init(const AsciiString &, const char *) = 0;
  virtual void Render(int, int, int, int) = 0;

  int m_index;
};
