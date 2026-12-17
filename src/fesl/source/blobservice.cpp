// cl: /O2 /G6 /EHsc- /GS
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O0065D2D0 name-evidence=F
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <stdio.h>
#include <string.h>
#include "fesl/blobservice.h"
#include "fesl/FeslConnectionHandler.h"
#include "fesl/GenAlloc.h"

int Base64Decode(int length, const char *source, char *destination);
void Base64Encode(unsigned int length, const char *source, char *destination);

extern FeslTransaction *s_blobTransactions[];
extern FeslTransaction s_removeBlob;
extern FeslTransaction s_updateBlobInfo;
extern FeslTransaction s_updateBlobContent;
extern FeslTransaction s_updateBlobRating;
extern FeslTransaction s_getBlobInfo;
extern FeslTransaction s_getBlobContent;
extern FeslTransaction s_topNBlobDownloads;
extern FeslTransaction s_topNBlobRatings;

// FUNCTION: BFME2 0x0065D2D0 size=205 name=?fetchContent@BlobService@@QAE_NPADI@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
bool BlobService::fetchContent(char *destination, unsigned int length)
{
    GenAlloc *allocator = Gen007EFFC0();
    unsigned int size = (length + 2) / 3 * 4 + 1;
    char *content = allocator->allocate(size, 2);
    if (content == 0)
    {
        GetFeslLog()->Printf(0, "--- out of memory\n");
        GetFeslLog()->AssertFailed("false", "\\views\\feslbuild_main\\jabba\\fesl\\source\\blobservice.cpp", 505);
        return false;
    }
    if (!m_reply->GetString("content", content, size))
    {
        Gen007EFFC0()->release(content, 0);
        return false;
    }
    Base64Decode((static_cast<int>(length) + 2) / 3 * 4, content, destination);
    Gen007EFFC0()->release(content, 0);
    return true;
}
// FUNCTION: BFME2 0x0065D3A0 size=865 name=?next@Rva007F05A0BlobCursor@@QAE_NPAVRva007F0CB0BlobRecord@@@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0065D740 size=17 name=?set@Rva0065D740Owner@@QAEXHH@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
void BlobInfo::setIconId(__int64 iconId)
{
    m_iconId = iconId;
}
// FUNCTION: BFME2 0x0065D790 size=10 name=?Set_User_Type@ParticleEmitterDefClass@@UAEXH@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0065D7A0 size=10 name=?set@Rva0065D7A0ByteField@@QAEXE@Z evidence=X:map request tier=B hypothesis:mm1-file-string-path
void BlobSearchQuery::setNameCaseSensitive(unsigned char value)
{
    m_nameCaseSensitive = value;
}
// FUNCTION: BFME2 0x0065D7B0 size=4 name=?get@Rva0065D7B0ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
unsigned char BlobSearchQuery::getNameCaseSensitive() const
{
    return m_nameCaseSensitive;
}
// FUNCTION: BFME2 0x0065D7C0 size=10 name=?set@Rva0065D7C0ByteSetter@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
void BlobSearchQuery::setNameWildcardMatch(unsigned char value)
{
    m_nameWildcardMatch = value;
}
// FUNCTION: BFME2 0x0065D7D0 size=4 name=?get@Rva0065D7D0ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
unsigned char BlobSearchQuery::getNameWildcardMatch() const
{
    return m_nameWildcardMatch;
}
// FUNCTION: BFME2 0x0065D7E0 size=10 name=?setError@W3DVideoBuffer@@QAEXH@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0065DB90 size=66 name=?vfunc_0x10@Rva0065E7A0Object@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-file-string-path
void BlobRequestWriter::RemoveBlob(FeslMessage *message, __int64 blobId)
{
    const char *transactionName = s_removeBlob.m_name;
    message->Clear();
    message->m_kind = 'blob';
    message->SetString("TXN", transactionName);
    message->SetInt64("blobId", blobId);
}
// FUNCTION: BFME2 0x0065DBE0 size=83 name=?vfunc_0x1C@Rva0065E7A0Object@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-file-string-path
void BlobRequestWriter::UpdateBlobRating(FeslMessage *message, __int64 blobId, int rating)
{
    const char *transactionName = s_updateBlobRating.m_name;
    message->Clear();
    message->m_kind = 'blob';
    message->SetString("TXN", transactionName);
    message->SetInt64("blobId", blobId);
    message->SetInt("rating", rating);
}
// FUNCTION: BFME2 0x0065DC40 size=66 name=?vfunc_0x20@Rva0065E7A0Object@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-file-string-path
void BlobRequestWriter::GetBlobInfo(FeslMessage *message, __int64 blobId)
{
    const char *transactionName = s_getBlobInfo.m_name;
    message->Clear();
    message->m_kind = 'blob';
    message->SetString("TXN", transactionName);
    message->SetInt64("blobId", blobId);
}
// FUNCTION: BFME2 0x0065DC90 size=66 name=?vfunc_0x24@Rva0065E7A0Object@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-file-string-path
void BlobRequestWriter::GetBlobContent(FeslMessage *message, __int64 blobId)
{
    const char *transactionName = s_getBlobContent.m_name;
    message->Clear();
    message->m_kind = 'blob';
    message->SetString("TXN", transactionName);
    message->SetInt64("blobId", blobId);
}
// FUNCTION: BFME2 0x0065DCE0 size=179 name=?lookup@Rva007F1160@@QAEPAURva007E9A50Entry@@PAVRva007E8810Message@@@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
FeslTransaction *BlobRequestWriter::lookup(FeslMessage *message)
{
    char text[32];
    if (!message->GetString("TXN", text, 32))
        return 0;
    for (FeslTransaction **entry = s_blobTransactions; *entry; ++entry)
    {
        if (strcmp((*entry)->m_name, text) == 0)
            return *entry;
    }
    return 0;
}
// FUNCTION: BFME2 0x0065DDA0 size=466 name=?write@Rva007F1220BlobWriter@@QAEXPAVRva007E8810Message@@PBURva007F1220Owner@@HPAX2PBURva007F1220Record@@@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0065DF80 size=171 name=?bfmeSubVIY@BfmeThingVIY@@QAEXPAVBfmeMsgVIX@@PAX1@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
void BlobRequestWriter::writeContent(FeslMessage *message, const char *content, unsigned int contentSize)
{
    GenAlloc *allocator = Gen007EFFC0();
    unsigned int size = (contentSize + 2) / 3 * 4 + 1;
    char *encoded = allocator->allocate(size, 2);
    if (encoded == 0)
    {
        GetFeslLog()->Printf(0, "--- out of memory\n");
        GetFeslLog()->AssertFailed("false", "\\views\\feslbuild_main\\jabba\\fesl\\source\\blobservice.cpp", 380);
        return;
    }
    Base64Encode(contentSize, content, encoded);
    message->SetRaw("content", encoded);
    Gen007EFFC0()->release(encoded, 0);
    message->SetInt("size", contentSize);
}
// FUNCTION: BFME2 0x0065E030 size=564 name=?write@Rva007F14B0BlobWriter@@SGXPAVRva007E8810Message@@_J_NPBQBDHPBURva007F14B0Record@@@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
void BlobRequestWriter::UpdateBlobInfo(FeslMessage *message, __int64 blobId, bool includeDownloadCount, const char *const *removeAttributes, int removeCount, const BlobInfo *info)
{
    const char *transactionName = s_updateBlobInfo.m_name;
    message->Clear();
    message->m_kind = 'blob';
    message->SetString("TXN", transactionName);
    message->SetInt64("blobId", blobId);
    if (info->m_formatType > -1)
        message->SetInt("formatType", info->m_formatType);
    if (info->m_iconId > -1)
        message->SetInt64("iconId", info->m_iconId);
    if (info->m_creator)
        message->SetString("creator", info->m_creator);
    if (info->m_name)
        message->SetString("name", info->m_name);
    if (info->m_version)
        message->SetString("version", info->m_version);
    if (info->m_shortDescription)
        message->SetString("shortDescription", info->m_shortDescription);
    if (info->m_longDescription)
        message->SetString("longDescription", info->m_longDescription);
    if (info->m_locale)
        message->SetString("locale", info->m_locale);
    if (includeDownloadCount)
        message->SetInt("downloadCount", 0);
    message->SetInt("attributes.[]", info->m_attributeCount);
    unsigned int i;
    for (i = 0; i < info->m_attributeCount; ++i)
    {
        char key[64] = { 0 };
        sprintf(key, "attributes.%d.name", i);
        message->SetString(key, info->m_attributes[i].m_name);
        sprintf(key, "attributes.%d.type", i);
        message->SetInt(key, 0);
        sprintf(key, "attributes.%d.value", i);
        message->SetString(key, info->m_attributes[i].m_value);
    }
    message->SetInt("removeAttributes.[]", removeCount);
    for (i = 0; i < static_cast<unsigned int>(removeCount); ++i)
    {
        char key[64] = { 0 };
        sprintf(key, "removeAttributes.%d", i);
        message->SetString(key, removeAttributes[i]);
    }
}
// FUNCTION: BFME2 0x0065E270 size=105 name=?bfmeGoVIY@BfmeThingVIY@@QAEXPAVBfmeMsgVIX@@PAX1111@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
void BlobRequestWriter::UpdateBlobContent(FeslMessage *message, __int64 blobId, const char *content, unsigned int contentSize, const char *version)
{
    const char *transactionName = s_updateBlobContent.m_name;
    message->Clear();
    message->m_kind = 'blob';
    message->SetString("TXN", transactionName);
    message->SetInt64("blobId", blobId);
    writeContent(message, content, contentSize);
    message->SetString("version", version);
}
// FUNCTION: BFME2 0x0065E2E0 size=154 name=?bfmeGoVJC@BfmeThingVJC@@QAEXPAVBfmeMsgVJC@@HHHHPAX1@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x0065E380 size=652 name=?serialize@Rva007F1800Search@@QAEXPAVRva007E8810Message@@HPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
void BlobRequestWriter::writeSearch(FeslMessage *message, int maxRecords, BlobSearchQuery *query)
{
    if (query->m_owner)
    {
        message->SetInt64("ownerId", query->m_owner->m_id);
        message->SetInt("ownerType", query->m_owner->m_type);
    }
    if (query->m_type > -1)
        message->SetInt("type", query->m_type);
    char date[12];
    date[0] = 0;
    if (query->m_createDateStart)
    {
        sprintf(date, "%02d/%02d/%4d", query->m_createDateStart->m_month, query->m_createDateStart->m_day, query->m_createDateStart->m_year);
        message->SetString("createDateStart", date);
    }
    if (query->m_createDateEnd)
    {
        sprintf(date, "%02d/%02d/%4d", query->m_createDateEnd->m_month, query->m_createDateEnd->m_day, query->m_createDateEnd->m_year);
        message->SetString("createDateEnd", date);
    }
    if (query->m_updateDateStart)
    {
        sprintf(date, "%02d/%02d/%4d", query->m_updateDateStart->m_month, query->m_updateDateStart->m_day, query->m_updateDateStart->m_year);
        message->SetString("updateDateStart", date);
    }
    if (query->m_updateDateEnd)
    {
        sprintf(date, "%02d/%02d/%4d", query->m_updateDateEnd->m_month, query->m_updateDateEnd->m_day, query->m_updateDateEnd->m_year);
        message->SetString("updateDateEnd", date);
    }
    if (query->m_name)
        message->SetString("name", query->m_name);
    message->SetFlag("nameCaseSensitive", query->m_nameCaseSensitive);
    message->SetFlag("nameWildcardMatch", query->m_nameWildcardMatch);
    if (query->m_sizeMin > -1)
        message->SetInt("sizeMin", query->m_sizeMin);
    else
        message->SetInt("sizeMin", 0);
    if (query->m_sizeMax > -1)
        message->SetInt("sizeMax", query->m_sizeMax);
    else
        message->SetInt("sizeMax", 0x19000);
    if (maxRecords > -1)
        message->SetInt("maxRecords", maxRecords);
    else
        message->SetInt("maxRecords", 0x4E20);
    message->SetInt("searchAttributes.[]", query->m_attributeCount);
    for (unsigned int i = 0; i < query->m_attributeCount; ++i)
    {
        char key[64] = { 0 };
        sprintf(key, "searchAttributes.%d.name", i);
        message->SetString(key, query->m_attributes[i].m_attribute->m_name);
        sprintf(key, "searchAttributes.%d.value", i);
        message->SetString(key, query->m_attributes[i].m_attribute->m_value);
        sprintf(key, "searchAttributes.%d.type", i);
        message->SetInt(key, query->m_attributes[i].m_type);
    }
}
// FUNCTION: BFME2 0x0065E610 size=171 name=?bfmeGoVJD@BfmeThingVJD@@QAEXPAVBfmeMsgVJC@@HHHHHPAX@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
void BlobRequestWriter::TopNBlobDownloads(FeslMessage *message, int ratingMin, int ratingMax, int topN, int periodType, int periodsPast, BlobSearchQuery *query)
{
    const char *transactionName = s_topNBlobDownloads.m_name;
    message->Clear();
    message->m_kind = 'blob';
    message->SetString("TXN", transactionName);
    writeSearch(message, topN, query);
    if (ratingMin > -1)
        message->SetInt("ratingMin", ratingMin);
    if (ratingMax > -1)
        message->SetInt("ratingMax", ratingMax);
    if (topN > 0)
        message->SetInt("topN", topN);
    if (periodType > -1)
        message->SetInt("periodType", periodType);
    if (periodsPast > -1)
        message->SetInt("periodsPast", periodsPast);
}
// FUNCTION: BFME2 0x0065E6C0 size=172 name=?bfmeGoVJE@BfmeThingVJE@@QAEXPAVBfmeMsgVJC@@HHHHHPAX@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
void BlobRequestWriter::TopNBlobRatings(FeslMessage *message, int downloadMin, int downloadMax, int topN, int periodType, int periodsPast, BlobSearchQuery *query)
{
    const char *transactionName = s_topNBlobRatings.m_name;
    message->Clear();
    message->m_kind = 'blob';
    message->SetString("TXN", transactionName);
    writeSearch(message, topN, query);
    if (downloadMin > -1)
        message->SetInt("downloadMin", downloadMin);
    if (downloadMax > -1)
        message->SetInt("downloadMax", downloadMax);
    if (topN > -1)
        message->SetInt("topN", topN);
    if (periodType > -1)
        message->SetInt("periodType", periodType);
    if (periodsPast > -1)
        message->SetInt("periodsPast", periodsPast);
}
// FUNCTION: BFME2 0x0065E7A0 size=45 name=?Rva0065E7A0@@YAPAVRva0065E7A0Object@@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-neighbour-shared-data
