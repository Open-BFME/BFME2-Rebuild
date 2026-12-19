#pragma once
// W3DAptComponentColorPicker.h: the Apt color-picker component, holding the
// picked image, its owner name, the cursor position, the current color and
// the sampled and seek flags, together with its width and height.
// Primary virtual table, inherited from AptColorPicker:
//   slot 0, the deleting destructor, is overridden here; it runs this
//     class's destructor and frees the object when asked to.
//   slot 1, Init, is overridden here to initialize the picker for the
//     named owner and image.
//   slot 2, Render, is overridden here to draw the picker.
// Secondary virtual table, inherited from AptCallbackHost:
//   slot 0 is the deleting-destructor adjustor for the secondary base;
//     it adjusts the object pointer back to the complete object and
//     enters the primary deleting destructor above.
// The destructor restores the primary and secondary tables, destroys the
// owner string, runs the AptCallbackHost destructor on the secondary
// subobject, and then runs the AptColorPicker destructor chain.
#include "Common/AsciiString.h"
#include "Common/Coord2D.h"
#include "GameClient/AptCallbackHost.h"
#include "GameClient/AptColorPicker.h"

class Image;

const Coord2D *Rva000A8F58Get();
const Coord2D *Rva000A8F5EGet();

class W3DAptComponentColorPicker : public AptColorPicker, public AptCallbackHost {
public:
  W3DAptComponentColorPicker();
  void ExternFunc(int, char *, bool);
  virtual ~W3DAptComponentColorPicker();
  virtual void Init(AsciiString const &, char const *);
  virtual void Render(int, int, int, int);

  const Image *m_image;
  AsciiString m_owner;
  float m_cursorX;
  float m_cursorY;
  unsigned int m_color;
  bool m_sample;
  bool m_seek;
  int m_width;
  int m_height;
};
typedef char W3DAptComponentColorPickerSize[sizeof(W3DAptComponentColorPicker) == 128 ? 1 : -1];
