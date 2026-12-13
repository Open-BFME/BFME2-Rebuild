#pragma once
#include "Common/AsciiString.h"
#include "Common/GameType.h"
#include <utility>
#include <vector>
struct FieldParse;
class TerrainTypeCollection;
// Target allocation is 0x30. Constructor 0x317F6F and collection traversal
// establish the name +4, texture +8 and intrusive next link +0x20.
// The constructor seeds the integer vector at +0x10 with one zero entry; the
// vector at +0x24 holds 8-byte name/value pairs.
class TerrainType
{
    friend class TerrainTypeCollection;
public:
    TerrainType();
    virtual ~TerrainType();
    TerrainType &operator=(const TerrainType &that);
    void friend_setName(AsciiString name);
    static const FieldParse m_terrainTypeFieldParseTable[];
    const FieldParse *getFieldParse() const { return m_terrainTypeFieldParseTable; }
    AsciiString getTexture() const;
    // The normal-map texture paired with this type's texture.
    AsciiString getNrmTexture() const;
private:
    AsciiString m_name; // 0x04
    AsciiString m_texture; // 0x08
    bool m_flag0C;
    unsigned char m_unk0x0D[3];
    _STL::vector<Int> m_values; // 0x10
    bool m_flag1C;
    unsigned char m_unk0x1D[3];
    TerrainType *m_next; // 0x20
    _STL::vector<_STL::pair<AsciiString, Int> > m_namedValues; // 0x24
};
typedef char check_TerrainType_size[sizeof(TerrainType) == 0x30 ? 1 : -1];

// The normal-map texture name derived from a terrain texture name.
AsciiString makeNrmTextureName(const AsciiString &textureName);
