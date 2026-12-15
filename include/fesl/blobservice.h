#pragma once

#include "fesl/TransactionMessage.h"

struct BlobOwner
{
    __int64 m_id;
    int m_type;
};

struct BlobDate
{
    int m_month;
    int m_day;
    int m_year;
};

struct BlobAttribute
{
    const char *m_name;
    const char *m_value;
};

struct BlobSearchAttribute
{
    BlobAttribute *m_attribute;
    int m_type;
};

// The filter of a blob search. A null pointer or a negative type leaves its key out; a negative
// size bound is sent as the default bound.
struct BlobSearchQuery
{
    void setNameCaseSensitive(unsigned char value);
    unsigned char getNameCaseSensitive() const;
    void setNameWildcardMatch(unsigned char value);
    unsigned char getNameWildcardMatch() const;

    BlobOwner *m_owner;
    int m_type;
    BlobDate *m_createDateStart;
    BlobDate *m_createDateEnd;
    BlobDate *m_updateDateStart;
    BlobDate *m_updateDateEnd;
    const char *m_name;
    unsigned char m_nameCaseSensitive;
    unsigned char m_nameWildcardMatch;
    int m_sizeMin;
    int m_sizeMax;
    BlobSearchAttribute *m_attributes;
    unsigned int m_attributeCount;
};

// The description of a blob; a negative number or a null string leaves its key out.
struct BlobInfo
{
    void setIconId(__int64 iconId);

    int m_formatType;
    __int64 m_iconId;
    const char *m_creator;
    const char *m_name;
    const char *m_version;
    const char *m_shortDescription;
    const char *m_longDescription;
    const char *m_locale;
    BlobAttribute *m_attributes;
    unsigned int m_attributeCount;
};

// Reached through the writer's owner by slot 1; its layout is not modelled.
class FeslServiceObject;

class BlobRequestWriter
{
public:
    virtual ~BlobRequestWriter();
    virtual FeslServiceObject *reserved1();
    virtual FeslTransaction *lookup(FeslMessage *message);
    virtual void AddBlob(FeslMessage *message, const BlobOwner *owner, int type, const char *content, unsigned int contentSize, const BlobInfo *info);
    virtual void RemoveBlob(FeslMessage *message, __int64 blobId);
    virtual void UpdateBlobInfo(FeslMessage *message, __int64 blobId, bool includeDownloadCount, const char *const *removeAttributes, int removeCount, const BlobInfo *info);
    virtual void UpdateBlobContent(FeslMessage *message, __int64 blobId, const char *content, unsigned int contentSize, const char *version);
    virtual void UpdateBlobRating(FeslMessage *message, __int64 blobId, int rating);
    virtual void GetBlobInfo(FeslMessage *message, __int64 blobId);
    virtual void GetBlobContent(FeslMessage *message, __int64 blobId);
    virtual void ListBlobInfo(FeslMessage *message, int ratingMin, int ratingMax, int downloadMin, int downloadMax, int maxRecords, BlobSearchQuery *query);
    virtual void TopNBlobDownloads(FeslMessage *message, int ratingMin, int ratingMax, int topN, int periodType, int periodsPast, BlobSearchQuery *query);
    virtual void TopNBlobRatings(FeslMessage *message, int downloadMin, int downloadMax, int topN, int periodType, int periodsPast, BlobSearchQuery *query);

    void writeContent(FeslMessage *message, const char *content, unsigned int contentSize);
    void writeSearch(FeslMessage *message, int maxRecords, BlobSearchQuery *query);

private:
    char m_unknown04[8];
};

class BlobService
{
public:
    bool fetchContent(char *destination, unsigned int length);

private:
    FeslMessage *m_reply;
};
