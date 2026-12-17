#pragma once

#include "fesl/TransactionMessage.h"

class FeslService
{
public:
    virtual ~FeslService();
};

class AccountService : public FeslService
{
public:
    virtual void GetCountryList(FeslMessage *msg);
    virtual void GetTos(FeslMessage *msg);
    virtual void Logout(FeslMessage *msg);
    virtual void GetSubAccounts(FeslMessage *msg);
    virtual void GetPersonas(FeslMessage *msg);
    virtual void GetEntitlements(FeslMessage *msg);
};
